"""Replay (fixture/mock) provider: no network, deterministic (FR-7.1, FR-7.4, TQ-5).

Serves the synthetic fixtures in ``fixtures/`` through the same parsers as the live provider.
It meters simulated requests exactly like the live provider would (same batching/paging), so
quota planning is testable offline. Faults can be injected per method for negative tests
(TQ-4), e.g. ``ReplayProvider(..., faults={"search_videos": [quota_error]})``.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from ..errors import YtMcpError
from ..models import (
    Channel,
    Playlist,
    PlaylistItem,
    Subscription,
    Video,
    parse_channel,
    parse_playlist,
    parse_playlist_item,
    parse_subscription,
    parse_video,
)
from ..services.text import tokenize
from ..validation import ChannelRef
from .base import Meter, NullMeter, chunks, dedupe
from .errors import api_error, no_channel_error


def load_fixtures(fixtures_dir: Path) -> dict[str, Any]:
    def read(name: str) -> Any:
        return json.loads((fixtures_dir / name).read_text(encoding="utf-8"))

    return {
        "videos": read("videos.json"),
        "channels": read("channels.json"),
        "playlists": read("playlist_items.json")["playlists"],
        "account": read("account_demo.json"),
    }


class ReplayProvider:
    mode = "replay"

    def __init__(
        self,
        fixtures: dict[str, Any],
        auth,
        meter: Meter | None = None,
        faults: dict[str, list[YtMcpError] | YtMcpError] | None = None,
        fail_insert_video_ids: set[str] | None = None,
    ):
        self.auth = auth
        self.meter = meter or NullMeter()
        self._video_items = {v["id"]: v for v in fixtures["videos"]["items"]}
        self._search_only = fixtures["videos"].get("search_only", [])
        self._channel_items = {c["id"]: c for c in fixtures["channels"]["items"]}
        self._playlists = {k: list(v) for k, v in fixtures["playlists"].items()}
        self._account = fixtures["account"]
        # A single error is "sticky" (raised on every call); a list is consumed in order
        # (``None`` entries mean "succeed this time"), then calls behave normally.
        self.faults: dict[str, Any] = dict(faults or {})
        self.fail_insert_video_ids = set(fail_insert_video_ids or ())
        self.calls: list[str] = []  # provider method names, for tests
        self.created: dict[str, dict[str, Any]] = {}  # simulated writes
        self._next_playlist = 1

    # ---- helpers ---------------------------------------------------------------------
    def _enter(self, name: str) -> None:
        self.calls.append(name)
        fault = self.faults.get(name)
        err = fault.pop(0) if isinstance(fault, list) and fault else fault
        if isinstance(err, YtMcpError):
            if err.code == "QUOTA_EXCEEDED":
                self.meter.mark_exhausted()
            raise err

    @staticmethod
    def _match_score(query_tokens: list[str], title: str, tags: list[str], desc: str) -> int:
        title_t, tag_t, desc_t = (
            set(tokenize(title)),
            set(tokenize(" ".join(tags))),
            set(tokenize(desc)),
        )
        score = 0
        for tok in query_tokens:
            score += 3 * (tok in title_t) + 2 * (tok in tag_t) + 1 * (tok in desc_t)
        return score

    # ---- public data -----------------------------------------------------------------
    def get_videos(self, ids: list[str], *, personal: bool = False) -> list[Video]:
        self._enter("get_videos")
        if personal:
            self.auth.require(write=False)
        ids = dedupe(ids)
        for _ in chunks(ids):
            self.meter.record("videos.list")
        return [parse_video(self._video_items[i]) for i in ids if i in self._video_items]

    def search_videos(
        self, query: str, max_results: int, relevance_language: str | None = None
    ) -> list[str]:
        self._enter("search_videos")
        for _ in range(max(1, math.ceil(max_results / 50))):
            self.meter.record("search.list")
        q = tokenize(query)
        scored = []
        for vid, item in self._video_items.items():
            sn = item["snippet"]
            s = self._match_score(q, sn["title"], sn.get("tags", []), sn.get("description", ""))
            if s:
                scored.append((s, sn.get("publishedAt", ""), vid))
        for extra in self._search_only:  # deleted/private videos still appear in search
            s = self._match_score(q, extra["title"], [], "")
            if s:
                scored.append((s, "", extra["id"]))
        scored.sort(key=lambda t: (-t[0], t[2]))
        return [vid for _, _, vid in scored[:max_results]]

    def search_channels(self, query: str, max_results: int) -> list[str]:
        self._enter("search_channels")
        self.meter.record("search.list")
        q = tokenize(query)
        scored = []
        for ch_id, item in self._channel_items.items():
            sn = item["snippet"]
            kw = item.get("brandingSettings", {}).get("channel", {}).get("keywords", "")
            s = self._match_score(q, sn["title"], kw.split(), sn.get("description", ""))
            if s:
                scored.append((s, ch_id))
        scored.sort(key=lambda t: (-t[0], t[1]))
        return [c for _, c in scored[:max_results]]

    def get_channels(self, ids: list[str]) -> list[Channel]:
        self._enter("get_channels")
        ids = dedupe(ids)
        for _ in chunks(ids):
            self.meter.record("channels.list")
        return [parse_channel(self._channel_items[i]) for i in ids if i in self._channel_items]

    def resolve_channel(self, ref: ChannelRef) -> str | None:
        if ref.kind == "id":
            return ref.value
        self._enter("resolve_channel")
        self.meter.record("channels.list")
        wanted = ref.value.lower().lstrip("@")
        for ch_id, item in self._channel_items.items():
            handle = (item["snippet"].get("customUrl") or "").lower().lstrip("@")
            if handle == wanted:
                return ch_id
        return None

    def get_playlist_items(
        self, playlist_id: str, max_results: int, personal: bool = False
    ) -> list[PlaylistItem]:
        self._enter("get_playlist_items")
        if personal:
            self.auth.require(write=False)
        items = self._playlists.get(playlist_id)
        fetched = min(len(items or []), max_results)
        self.meter.record("playlistItems.list", max(1, math.ceil(fetched / 50)))
        if items is None:
            raise api_error(404, {"error": {"errors": [{"reason": "playlistNotFound"}]}})
        return [parse_playlist_item(i) for i in items[:max_results]]

    # ---- personal data ---------------------------------------------------------------
    def get_liked_videos(self, max_results: int) -> list[Video]:
        self._enter("get_liked_videos")
        self.auth.require(write=False)
        self.meter.record("videos.list")
        ids = self._account.get("liked_video_ids", [])[:max_results]
        return [parse_video(self._video_items[i]) for i in ids if i in self._video_items]

    def get_subscriptions(self, max_results: int) -> list[Subscription]:
        self._enter("get_subscriptions")
        self.auth.require(write=False)
        self.meter.record("subscriptions.list")
        return [parse_subscription(s) for s in self._account.get("subscriptions", [])][:max_results]

    def get_my_playlists(self, max_results: int) -> list[Playlist]:
        self._enter("get_my_playlists")
        self.auth.require(write=False)
        self.meter.record("playlists.list")
        mine = [parse_playlist(p) for p in self._account.get("playlists", [])]
        mine += [
            Playlist(pid, data["title"], len(data["items"]), data["privacy"], data["description"])
            for pid, data in self.created.items()
        ]
        return mine[:max_results]

    def get_my_channel_id(self) -> str | None:
        self._enter("get_my_channel_id")
        self.auth.require(write=False)
        self.meter.record("channels.list")
        return self._account.get("channel_id") if self.auth.has_channel else None

    # ---- writes (simulated) ----------------------------------------------------------
    def insert_playlist(self, title: str, description: str, privacy: str) -> str:
        self._enter("insert_playlist")
        self.auth.require(write=True)
        self.meter.record("playlists.insert")
        if not self.auth.has_channel:
            raise no_channel_error()
        pid = f"PLreplayCreated{self._next_playlist:09d}"
        self._next_playlist += 1
        self.created[pid] = {
            "title": title,
            "description": description,
            "privacy": privacy,
            "items": [],
        }
        self._playlists[pid] = []
        return pid

    def insert_playlist_item(self, playlist_id: str, video_id: str, position: int) -> None:
        self._enter("insert_playlist_item")
        self.auth.require(write=True)
        self.meter.record("playlistItems.insert")
        if video_id in self.fail_insert_video_ids or video_id not in self._video_items:
            raise api_error(404, {"error": {"errors": [{"reason": "videoNotFound"}]}})
        self.created[playlist_id]["items"].append(video_id)
        sn = self._video_items[video_id]["snippet"]
        self._playlists[playlist_id].append(
            {
                "snippet": {
                    "title": sn["title"],
                    "position": position,
                    "resourceId": {"videoId": video_id},
                },
                "contentDetails": {"videoId": video_id},
            }
        )
