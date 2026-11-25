"""Domain models and parsers from YouTube Data API v3 resource JSON.

Both the live provider and the replay (fixture) provider produce raw API-shaped JSON and
use the *same* parsers below, so integration tests over fixtures exercise the real parsing
code (TQ-2). Missing fields (tags, statistics, language) are tolerated (FR-1.3, FR-2.3).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .durations import parse_iso8601_duration, seconds_to_minutes

# Standard YouTube video category IDs (stable; avoids spending quota on videoCategories.list).
CATEGORY_NAMES: dict[str, str] = {
    "1": "Film & Animation",
    "2": "Autos & Vehicles",
    "10": "Music",
    "15": "Pets & Animals",
    "17": "Sports",
    "19": "Travel & Events",
    "20": "Gaming",
    "22": "People & Blogs",
    "23": "Comedy",
    "24": "Entertainment",
    "25": "News & Politics",
    "26": "Howto & Style",
    "27": "Education",
    "28": "Science & Technology",
    "29": "Nonprofits & Activism",
}


@dataclass
class Video:
    id: str
    title: str
    description: str = ""
    tags: list[str] = field(default_factory=list)
    category_id: str | None = None
    duration_seconds: int | None = None
    channel_id: str = ""
    channel_title: str = ""
    published_at: str | None = None
    default_language: str | None = None
    default_audio_language: str | None = None
    privacy_status: str | None = None
    live_broadcast_content: str = "none"
    view_count: int | None = None  # display only: never used for FR-5 selection (FR-5.8)
    like_count: int | None = None

    @property
    def category_name(self) -> str | None:
        return CATEGORY_NAMES.get(self.category_id or "")

    @property
    def duration_minutes(self) -> float | None:
        return seconds_to_minutes(self.duration_seconds)

    @property
    def language(self) -> str | None:
        """Best available language metadata (audio language preferred)."""
        return self.default_audio_language or self.default_language

    @property
    def is_available(self) -> bool:
        """Public (or unknown) and not an upcoming/live broadcast (FR-1.2)."""
        if self.privacy_status not in (None, "public"):
            return False
        return self.live_broadcast_content in ("none", "", None)

    @property
    def text(self) -> str:
        return f"{self.title}\n{self.description}"

    def to_public(self, description_chars: int = 300) -> dict[str, Any]:
        desc = self.description or ""
        if len(desc) > description_chars:
            desc = desc[:description_chars].rstrip() + "..."
        return {
            "video_id": self.id,
            "url": f"https://www.youtube.com/watch?v={self.id}",
            "title": self.title,
            "channel_id": self.channel_id,
            "channel_title": self.channel_title,
            "published_at": self.published_at,
            "duration_minutes": self.duration_minutes,
            "category": self.category_name,
            "tags": self.tags[:15],
            "language": self.language,
            "description_excerpt": desc,
        }


@dataclass
class Channel:
    id: str
    title: str
    description: str = ""
    custom_url: str | None = None
    keywords: str = ""
    topic_categories: list[str] = field(default_factory=list)
    subscriber_count: int | None = None  # None when hidden (FR-2.3)
    video_count: int | None = None
    uploads_playlist_id: str | None = None
    country: str | None = None

    def to_public(self) -> dict[str, Any]:
        return {
            "channel_id": self.id,
            "url": f"https://www.youtube.com/channel/{self.id}",
            "title": self.title,
            "handle": self.custom_url,
            "subscriber_count": self.subscriber_count,
            "video_count": self.video_count,
            "statistics_hidden": self.subscriber_count is None,
            "topics": [t.rsplit("/", 1)[-1].replace("_", " ") for t in self.topic_categories],
        }


@dataclass
class Subscription:
    channel_id: str
    title: str
    subscribed_at: str | None = None


@dataclass
class Playlist:
    id: str
    title: str
    item_count: int | None = None
    privacy_status: str | None = None
    description: str = ""


@dataclass
class PlaylistItem:
    video_id: str
    title: str = ""
    description: str = ""
    added_at: str | None = None
    position: int | None = None


def _int_or_none(value: Any) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def parse_video(item: dict[str, Any]) -> Video:
    snippet = item.get("snippet", {}) or {}
    details = item.get("contentDetails", {}) or {}
    stats = item.get("statistics", {}) or {}
    status = item.get("status", {}) or {}
    return Video(
        id=item["id"] if isinstance(item.get("id"), str) else item.get("id", {}).get("videoId", ""),
        title=snippet.get("title", ""),
        description=snippet.get("description", "") or "",
        tags=list(snippet.get("tags") or []),
        category_id=snippet.get("categoryId"),
        duration_seconds=parse_iso8601_duration(details.get("duration")),
        channel_id=snippet.get("channelId", ""),
        channel_title=snippet.get("channelTitle", ""),
        published_at=snippet.get("publishedAt"),
        default_language=snippet.get("defaultLanguage"),
        default_audio_language=snippet.get("defaultAudioLanguage"),
        privacy_status=status.get("privacyStatus"),
        live_broadcast_content=snippet.get("liveBroadcastContent", "none") or "none",
        view_count=_int_or_none(stats.get("viewCount")),
        like_count=_int_or_none(stats.get("likeCount")),
    )


def parse_channel(item: dict[str, Any]) -> Channel:
    snippet = item.get("snippet", {}) or {}
    stats = item.get("statistics", {}) or {}
    branding = (item.get("brandingSettings", {}) or {}).get("channel", {}) or {}
    topics = (item.get("topicDetails", {}) or {}).get("topicCategories", []) or []
    uploads = ((item.get("contentDetails", {}) or {}).get("relatedPlaylists", {}) or {}).get(
        "uploads"
    )
    hidden = bool(stats.get("hiddenSubscriberCount"))
    return Channel(
        id=item.get("id", ""),
        title=snippet.get("title", ""),
        description=snippet.get("description", "") or "",
        custom_url=snippet.get("customUrl"),
        keywords=branding.get("keywords", "") or "",
        topic_categories=list(topics),
        subscriber_count=None if hidden else _int_or_none(stats.get("subscriberCount")),
        video_count=_int_or_none(stats.get("videoCount")),
        uploads_playlist_id=uploads,
        country=snippet.get("country"),
    )


def parse_subscription(item: dict[str, Any]) -> Subscription:
    snippet = item.get("snippet", {}) or {}
    return Subscription(
        channel_id=(snippet.get("resourceId", {}) or {}).get("channelId", ""),
        title=snippet.get("title", ""),
        subscribed_at=snippet.get("publishedAt"),
    )


def parse_playlist(item: dict[str, Any]) -> Playlist:
    snippet = item.get("snippet", {}) or {}
    return Playlist(
        id=item.get("id", ""),
        title=snippet.get("title", ""),
        item_count=_int_or_none((item.get("contentDetails", {}) or {}).get("itemCount")),
        privacy_status=(item.get("status", {}) or {}).get("privacyStatus"),
        description=snippet.get("description", "") or "",
    )


def parse_playlist_item(item: dict[str, Any]) -> PlaylistItem:
    snippet = item.get("snippet", {}) or {}
    details = item.get("contentDetails", {}) or {}
    video_id = details.get("videoId") or (snippet.get("resourceId", {}) or {}).get("videoId", "")
    return PlaylistItem(
        video_id=video_id,
        title=snippet.get("title", ""),
        description=snippet.get("description", "") or "",
        added_at=snippet.get("publishedAt"),
        position=_int_or_none(snippet.get("position")),
    )


def video_to_cache(video: Video) -> dict[str, Any]:
    return asdict(video)


def video_from_cache(data: dict[str, Any]) -> Video:
    return Video(**data)


def channel_to_cache(channel: Channel) -> dict[str, Any]:
    return asdict(channel)


def channel_from_cache(data: dict[str, Any]) -> Channel:
    return Channel(**data)
