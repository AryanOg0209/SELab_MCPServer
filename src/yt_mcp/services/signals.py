"""Collect the authorised user's account signals: likes, subscriptions, playlists.

Used by FR-3 (recommend_videos) and FR-4 (analyze_engagement).
* Requires OAuth read access (FR-3.1). Watch history is NOT available from the API and is
  never requested or implied.
* Each source is read independently. If one cannot be accessed, it is reported and the
  remaining sources are used (FR-3.3, FR-4.3, SRS 2.7).
* Personal data is held in memory for the request only; it is not cached or logged (NFR-7).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from ..context import AppContext
from ..errors import YtMcpError
from ..models import Playlist, PlaylistItem, Subscription, Video
from ..quota import QuotaPlan

MAX_ITEMS = 50
MAX_PLAYLISTS = 3
ITEMS_PER_PLAYLIST = 25
GLOBAL_ERRORS = {"AUTH_REQUIRED", "AUTH_EXPIRED", "INSUFFICIENT_SCOPE"}

WATCH_HISTORY_NOTICE = (
    "Based only on your liked videos, subscriptions and playlists. The YouTube Data API does "
    "not provide watch history or watch time, so nothing here is watch history."
)


@dataclass
class Signals:
    liked: list[Video] = field(default_factory=list)
    subscriptions: list[Subscription] = field(default_factory=list)
    playlists: list[Playlist] = field(default_factory=list)
    playlist_entries: list[tuple[PlaylistItem, Playlist]] = field(default_factory=list)
    playlist_videos: dict[str, Video] = field(default_factory=dict)
    sources: dict[str, dict[str, Any]] = field(default_factory=dict)

    @property
    def content_videos(self) -> list[Video]:
        """Liked videos plus videos saved in playlists (de-duplicated)."""
        seen: dict[str, Video] = {v.id: v for v in self.liked}
        for vid, v in self.playlist_videos.items():
            seen.setdefault(vid, v)
        return list(seen.values())

    @property
    def is_empty(self) -> bool:
        return not (self.liked or self.subscriptions or self.playlist_entries)


def plan_signals(plan: QuotaPlan) -> QuotaPlan:
    plan.add("videos.list")  # liked videos (myRating=like), one page
    plan.add("subscriptions.list")
    plan.add("playlists.list")
    plan.add("playlistItems.list", MAX_PLAYLISTS)
    plan.add("videos.list", math.ceil(MAX_PLAYLISTS * ITEMS_PER_PLAYLIST / 50))
    return plan


def _status(items: list, reason: str | None = None) -> dict[str, Any]:
    if reason:
        return {"status": "unavailable", "count": 0, "reason": reason}
    return {"status": "ok" if items else "empty", "count": len(items)}


def collect_signals(ctx: AppContext) -> Signals:
    ctx.auth.require(write=False)  # FR-3.1: OAuth required before any personal read
    sig = Signals()
    errors: list[YtMcpError] = []

    def attempt(name: str, fn):
        try:
            result = fn()
            sig.sources[name] = _status(result)
            return result
        except YtMcpError as err:
            if err.code in GLOBAL_ERRORS:
                raise
            errors.append(err)
            sig.sources[name] = _status([], f"{err.code}: {err.message}")
            return []

    sig.liked = attempt("liked_videos", lambda: ctx.provider.get_liked_videos(MAX_ITEMS))
    sig.subscriptions = attempt("subscriptions", lambda: ctx.provider.get_subscriptions(MAX_ITEMS))
    sig.playlists = attempt("playlists", lambda: ctx.provider.get_my_playlists(MAX_ITEMS))

    failed_playlists: list[dict[str, str]] = []

    def read_playlist_items():
        entries: list[tuple[PlaylistItem, Playlist]] = []
        for pl in sig.playlists[:MAX_PLAYLISTS]:
            try:
                for item in ctx.provider.get_playlist_items(
                    pl.id, ITEMS_PER_PLAYLIST, personal=True
                ):
                    entries.append((item, pl))
            except YtMcpError as err:
                if err.code in GLOBAL_ERRORS:
                    raise
                errors.append(err)
                failed_playlists.append({"title": pl.title, "error_code": err.code})
        return entries

    for source in ("liked_videos", "subscriptions", "playlists"):
        sig.sources[source]["sample_limit"] = MAX_ITEMS

    if sig.playlists:
        sig.playlist_entries = read_playlist_items()
        inspected = sig.playlists[:MAX_PLAYLISTS]
        item_source = _status(sig.playlist_entries)
        item_source.update(
            playlists_inspected=len(inspected),
            playlist_limit=MAX_PLAYLISTS,
            per_playlist_limit=ITEMS_PER_PLAYLIST,
            sample_capped=len(sig.playlists) > MAX_PLAYLISTS
            or any(
                p.item_count is not None and p.item_count > ITEMS_PER_PLAYLIST for p in inspected
            ),
        )
        if failed_playlists:
            item_source["status"] = (
                "unavailable" if len(failed_playlists) == len(inspected) else "partial"
            )
            item_source["reason"] = "Some playlist item reads failed."
            item_source["failed_playlists"] = failed_playlists
        sig.sources["playlist_items"] = item_source
        ids = list(dict.fromkeys(item.video_id for item, _ in sig.playlist_entries))
        if ids:
            videos = attempt("playlist_videos", lambda: ctx.provider.get_videos(ids, personal=True))
            sig.playlist_videos = {v.id: v for v in videos}

    if (
        sig.is_empty
        and errors
        and any(e.code in ("QUOTA_EXCEEDED", "RATE_LIMITED") for e in errors)
    ):
        raise next(e for e in errors if e.code in ("QUOTA_EXCEEDED", "RATE_LIMITED"))
    return sig


def no_data_response(sig: Signals, what: str) -> dict[str, Any]:
    return {
        "status": "no_data",
        "message": f"No usable account signals were found, so no {what} can be produced. "
        "Like some videos, subscribe to channels or save videos to playlists, then try again.",
        "signal_sources": sig.sources,
        "notice": WATCH_HISTORY_NOTICE,
    }
