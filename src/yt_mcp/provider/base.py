"""YouTubeProvider interface (FR-7.1, SRS 3.3).

The provider isolates every YouTube Data API call from ranking/playlist logic. There are two
implementations:
  * ``LiveProvider``   - HTTPS calls to the official YouTube Data API v3 (provider/live.py)
  * ``ReplayProvider`` - recorded/synthetic fixtures, no network (provider/replay.py)
``CachingProvider`` (provider/cached.py) wraps either one to add TTL caching.

Each implementation reports every API request it performs to a ``Meter`` so that the quota
ledger tracks usage per request (FR-7.2).
"""

from __future__ import annotations

from typing import Protocol

from ..models import Channel, Playlist, PlaylistItem, Subscription, Video
from ..validation import ChannelRef

MAX_IDS_PER_CALL = 50  # videos.list / channels.list accept up to 50 IDs (batching, NFR-2)


class Meter(Protocol):
    def record(self, method: str, count: int = 1, *, retry: bool = False) -> None: ...

    def mark_exhausted(self) -> None: ...


class NullMeter:
    def record(self, method: str, count: int = 1, *, retry: bool = False) -> None:
        return None

    def mark_exhausted(self) -> None:
        return None


class YouTubeProvider(Protocol):
    mode: str

    # ---- public data (API key or OAuth) ----------------------------------------------
    def get_videos(self, ids: list[str], *, personal: bool = False) -> list[Video]:
        """Fetch video metadata by ID, with explicit OAuth for personal reads."""

    def search_videos(
        self, query: str, max_results: int, relevance_language: str | None = None
    ) -> list[str]:
        """search.list(type=video) -> ordered, de-duplicated video IDs."""

    def search_channels(self, query: str, max_results: int) -> list[str]:
        """search.list(type=channel) -> ordered, de-duplicated channel IDs."""

    def get_channels(self, ids: list[str]) -> list[Channel]:
        """channels.list(part=snippet,statistics,contentDetails,brandingSettings,topicDetails)."""

    def resolve_channel(self, ref: ChannelRef) -> str | None:
        """channels.list(forHandle=... | forUsername=...) -> channel ID or None."""

    def get_playlist_items(
        self, playlist_id: str, max_results: int, personal: bool = False
    ) -> list[PlaylistItem]:
        """playlistItems.list(playlistId=...) with pagination (50 per page).

        ``personal=True`` for the user's own (possibly private) playlists -> OAuth required.
        """

    # ---- personal data (OAuth youtube.readonly) --------------------------------------
    def get_liked_videos(self, max_results: int) -> list[Video]:
        """videos.list(myRating=like)."""

    def get_subscriptions(self, max_results: int) -> list[Subscription]:
        """subscriptions.list(mine=true)."""

    def get_my_playlists(self, max_results: int) -> list[Playlist]:
        """playlists.list(mine=true)."""

    def get_my_channel_id(self) -> str | None:
        """channels.list(mine=true) -> None when the account has no YouTube channel."""

    # ---- writes (OAuth write scope; only reachable from create_playlist) -------------
    def insert_playlist(self, title: str, description: str, privacy: str) -> str:
        """playlists.insert -> new playlist ID (50 units)."""

    def insert_playlist_item(self, playlist_id: str, video_id: str, position: int) -> None:
        """playlistItems.insert (50 units)."""


def chunks(items: list[str], size: int = MAX_IDS_PER_CALL) -> list[list[str]]:
    return [items[i : i + size] for i in range(0, len(items), size)]


def dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return out
