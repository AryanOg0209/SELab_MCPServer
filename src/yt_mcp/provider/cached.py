"""Caching decorator around any provider (FR-7.3, FR-7.4, NFR-1, NFR-2, NFR-7, ADR-003).

* Public metadata only: videos, channels, search results, channel uploads lists.
* Personal data (likes, subscriptions, own playlists) is never cached (NFR-7).
* Writes are never cached and always pass through.
* TTL per resource kind, clamped to 30 days; expired rows are purged at start-up and during server operation.
A cache hit makes no network call and costs no quota.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

from ..config import MAX_CACHE_TTL_SECONDS, Settings
from ..models import (
    Channel,
    PlaylistItem,
    Video,
    channel_from_cache,
    channel_to_cache,
    video_from_cache,
    video_to_cache,
)
from ..storage import Storage
from ..validation import ChannelRef


class CachingProvider:
    def __init__(
        self,
        inner,
        storage: Storage,
        settings: Settings,
        require_network: Callable[[], None] = lambda: None,
    ):
        self.inner = inner
        self.require_network = require_network
        self.storage = storage
        self.settings = settings
        self.mode = inner.mode
        self.hits = 0
        self.misses = 0
        self._snapshot: ContextVar[dict[str, Any] | None] = ContextVar(
            "cache_snapshot", default=None
        )
        storage.cache_purge_expired(MAX_CACHE_TTL_SECONDS)
        storage.cache_purge_non_public_videos()

    @contextmanager
    def cache_snapshot(self):
        """Reuse entries observed during preflight even if they expire before dispatch."""
        token = self._snapshot.set({})
        try:
            yield
        finally:
            self._snapshot.reset(token)

    def _cache_read(self, key: str, *, for_plan: bool = False) -> Any | None:
        snapshot = self._snapshot.get()
        if snapshot is not None and key in snapshot:
            return snapshot[key]
        value = self.storage.cache_get(key)
        if for_plan and snapshot is not None and value is not None:
            snapshot[key] = value
        return value

    def cached_video(self, video_id: str) -> Video | None:
        return self._video_cache(video_id, for_plan=True)

    def _video_cache(self, video_id: str, *, for_plan: bool) -> Video | None:
        data = self._cache_read(self._key("video", video_id), for_plan=for_plan)
        if data is not None and data.get("privacy_status") == "public":
            return video_from_cache(data)
        return None

    def cached_channel(self, channel_id: str) -> Channel | None:
        data = self._cache_read(self._key("channel", channel_id), for_plan=True)
        return channel_from_cache(data) if data is not None else None

    def cached_resolution(self, ref: ChannelRef) -> str | None:
        if ref.kind == "id":
            return ref.value
        return self._cache_read(
            self._key("channel_ref", ref.kind, ref.value.lower()), for_plan=True
        )

    def cached_uploads(self, playlist_id: str, limit: int) -> list[PlaylistItem] | None:
        data = self._cache_read(self._key("uploads", playlist_id, limit), for_plan=True)
        return [PlaylistItem(**item) for item in data] if data is not None else None

    def _search_key(self, kind: str, query: str, limit: int, language: str | None) -> str:
        args = (kind, query.lower(), limit)
        return (
            self._key("search", *args, language or "")
            if kind == "v"
            else self._key("search", *args)
        )

    def cached_search(
        self, kind: str, query: str, limit: int, language: str | None = None
    ) -> list[str] | None:
        return self._cache_read(self._search_key(kind, query, limit, language), for_plan=True)

    def _ttl(self, kind: str) -> int:
        return self.settings.cache_ttls.get(kind, 0)

    def _key(self, kind: str, *parts: Any) -> str:
        raw = "|".join(str(p) for p in parts)
        if len(raw) > 120:
            raw = hashlib.sha256(raw.encode()).hexdigest()
        return f"{self.mode}:{kind}:{raw}"

    # ---- cached reads ----------------------------------------------------------------
    def get_videos(self, ids: list[str], *, personal: bool = False) -> list[Video]:
        if personal:
            return self.inner.get_videos(ids, personal=True)
        found: dict[str, Video] = {}
        missing = []
        for vid in ids:
            video = self._video_cache(vid, for_plan=False)
            if video is not None:
                found[vid] = video
                self.hits += 1
            elif vid not in missing:
                missing.append(vid)
        if missing:
            self.misses += len(missing)
            self.require_network()
            for video in self.inner.get_videos(missing):
                if video.privacy_status not in ("public", "unlisted"):
                    continue
                found[video.id] = video
                if video.privacy_status == "public":
                    self.storage.cache_put(
                        self._key("video", video.id),
                        "video",
                        video_to_cache(video),
                        self._ttl("video"),
                    )
        return [found[v] for v in dict.fromkeys(ids) if v in found]

    def get_channels(self, ids: list[str]) -> list[Channel]:
        found: dict[str, Channel] = {}
        missing = []
        for cid in ids:
            data = self._cache_read(self._key("channel", cid))
            if data is not None:
                found[cid] = channel_from_cache(data)
                self.hits += 1
            elif cid not in missing:
                missing.append(cid)
        if missing:
            self.misses += len(missing)
            self.require_network()
            for ch in self.inner.get_channels(missing):
                found[ch.id] = ch
                self.storage.cache_put(
                    self._key("channel", ch.id),
                    "channel",
                    channel_to_cache(ch),
                    self._ttl("channel"),
                )
        return [found[c] for c in dict.fromkeys(ids) if c in found]

    def search_videos(
        self,
        query: str,
        max_results: int,
        relevance_language: str | None = None,
        *,
        cache_result: bool = True,
    ) -> list[str]:
        if not cache_result:  # a personalised search may include terms from private account data
            self.require_network()
            return self.inner.search_videos(query, max_results, relevance_language)
        key = self._search_key("v", query, max_results, relevance_language)
        data = self._cache_read(key)
        if data is not None:
            self.hits += 1
            return list(data)
        self.misses += 1
        self.require_network()
        ids = self.inner.search_videos(query, max_results, relevance_language)
        self.storage.cache_put(key, "search", ids, self._ttl("search"))
        return ids

    def search_channels(self, query: str, max_results: int) -> list[str]:
        key = self._search_key("c", query, max_results, None)
        data = self._cache_read(key)
        if data is not None:
            self.hits += 1
            return list(data)
        self.misses += 1
        self.require_network()
        ids = self.inner.search_channels(query, max_results)
        self.storage.cache_put(key, "search", ids, self._ttl("search"))
        return ids

    def resolve_channel(self, ref: ChannelRef) -> str | None:
        if ref.kind == "id":
            return ref.value
        key = self._key("channel_ref", ref.kind, ref.value.lower())
        data = self._cache_read(key)
        if data is not None:
            self.hits += 1
            return data
        self.misses += 1
        self.require_network()
        cid = self.inner.resolve_channel(ref)
        if cid:
            self.storage.cache_put(key, "channel", cid, self._ttl("channel"))
        return cid

    def get_playlist_items(
        self, playlist_id: str, max_results: int, personal: bool = False
    ) -> list[PlaylistItem]:
        if personal:  # never cache personal data
            return self.inner.get_playlist_items(playlist_id, max_results, personal=True)
        key = self._key("uploads", playlist_id, max_results)
        data = self._cache_read(key)
        if data is not None:
            self.hits += 1
            return [PlaylistItem(**d) for d in data]
        self.misses += 1
        self.require_network()
        items = self.inner.get_playlist_items(playlist_id, max_results)
        self.storage.cache_put(key, "uploads", [vars(i) for i in items], self._ttl("uploads"))
        return items

    # ---- pass-through (personal data and writes are not cached) -----------------------
    def __getattr__(self, name: str):
        return getattr(self.inner, name)

    def stats(self) -> dict[str, Any]:
        return {"hits": self.hits, "misses": self.misses, "entries": self.storage.cache_stats()}
