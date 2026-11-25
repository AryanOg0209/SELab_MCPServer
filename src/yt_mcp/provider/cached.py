"""Caching decorator around any provider (FR-7.3, FR-7.4, NFR-1, NFR-2, NFR-7, ADR-003).

* Public metadata only: videos, channels, search results, channel uploads lists.
* Personal data (likes, subscriptions, own playlists) is never cached (NFR-7).
* Writes are never cached and always pass through.
* TTL per resource kind, clamped to 30 days; expired rows are purged at start-up.
A cache hit makes no network call and costs no quota.
"""

from __future__ import annotations

import hashlib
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
    def __init__(self, inner, storage: Storage, settings: Settings):
        self.inner = inner
        self.storage = storage
        self.settings = settings
        self.mode = inner.mode
        self.hits = 0
        self.misses = 0
        storage.cache_purge_expired(MAX_CACHE_TTL_SECONDS)

    def _ttl(self, kind: str) -> int:
        return self.settings.cache_ttls.get(kind, 0)

    def _key(self, kind: str, *parts: Any) -> str:
        raw = "|".join(str(p) for p in parts)
        if len(raw) > 120:
            raw = hashlib.sha256(raw.encode()).hexdigest()
        return f"{self.mode}:{kind}:{raw}"

    # ---- cached reads ----------------------------------------------------------------
    def get_videos(self, ids: list[str]) -> list[Video]:
        found: dict[str, Video] = {}
        missing = []
        for vid in ids:
            data = self.storage.cache_get(self._key("video", vid))
            if data is not None:
                found[vid] = video_from_cache(data)
                self.hits += 1
            elif vid not in missing:
                missing.append(vid)
        if missing:
            self.misses += len(missing)
            for video in self.inner.get_videos(missing):
                found[video.id] = video
                self.storage.cache_put(
                    self._key("video", video.id), "video", video_to_cache(video), self._ttl("video")
                )
        return [found[v] for v in dict.fromkeys(ids) if v in found]

    def get_channels(self, ids: list[str]) -> list[Channel]:
        found: dict[str, Channel] = {}
        missing = []
        for cid in ids:
            data = self.storage.cache_get(self._key("channel", cid))
            if data is not None:
                found[cid] = channel_from_cache(data)
                self.hits += 1
            elif cid not in missing:
                missing.append(cid)
        if missing:
            self.misses += len(missing)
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
        self, query: str, max_results: int, relevance_language: str | None = None
    ) -> list[str]:
        key = self._key("search", "v", query.lower(), max_results, relevance_language or "")
        data = self.storage.cache_get(key)
        if data is not None:
            self.hits += 1
            return list(data)
        self.misses += 1
        ids = self.inner.search_videos(query, max_results, relevance_language)
        self.storage.cache_put(key, "search", ids, self._ttl("search"))
        return ids

    def search_channels(self, query: str, max_results: int) -> list[str]:
        key = self._key("search", "c", query.lower(), max_results)
        data = self.storage.cache_get(key)
        if data is not None:
            self.hits += 1
            return list(data)
        self.misses += 1
        ids = self.inner.search_channels(query, max_results)
        self.storage.cache_put(key, "search", ids, self._ttl("search"))
        return ids

    def resolve_channel(self, ref: ChannelRef) -> str | None:
        if ref.kind == "id":
            return ref.value
        key = self._key("channel_ref", ref.kind, ref.value.lower())
        data = self.storage.cache_get(key)
        if data is not None:
            self.hits += 1
            return data
        self.misses += 1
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
        data = self.storage.cache_get(key)
        if data is not None:
            self.hits += 1
            return [PlaylistItem(**d) for d in data]
        self.misses += 1
        items = self.inner.get_playlist_items(playlist_id, max_results)
        self.storage.cache_put(key, "uploads", [vars(i) for i in items], self._ttl("uploads"))
        return items

    # ---- pass-through (personal data and writes are not cached) -----------------------
    def __getattr__(self, name: str):
        return getattr(self.inner, name)

    def stats(self) -> dict[str, Any]:
        return {"hits": self.hits, "misses": self.misses, "entries": self.storage.cache_stats()}
