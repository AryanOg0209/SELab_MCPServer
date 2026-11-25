"""Live provider: official YouTube Data API v3 over HTTPS (FR-7.1, NFR-1, NFR-8).

* Timeout of 10 s per request and at most 2 retries for transient errors (NFR-1).
* Every request that reaches YouTube is recorded in the quota ledger via the Meter (FR-7.2).
* Public reads use the API key when configured, otherwise the OAuth token.
* No scraping and no unofficial endpoints: only ``https://www.googleapis.com/youtube/v3``.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any

import httpx

from ..config import Settings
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
from ..validation import ChannelRef
from .base import Meter, NullMeter, chunks, dedupe
from .errors import api_error, network_error

log = logging.getLogger("yt_mcp.live")

BASE_URL = "https://www.googleapis.com/youtube/v3"
VIDEO_PARTS = "snippet,contentDetails,statistics,status"
CHANNEL_PARTS = "snippet,statistics,contentDetails,brandingSettings,topicDetails"


class LiveProvider:
    mode = "live"

    def __init__(
        self,
        settings: Settings,
        auth,
        meter: Meter | None = None,
        http: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.settings = settings
        self.auth = auth
        self.meter = meter or NullMeter()
        self.http = http or httpx.Client(
            base_url=BASE_URL, timeout=httpx.Timeout(settings.http_timeout_seconds)
        )
        self.sleep = sleep

    # ---- HTTP core -------------------------------------------------------------------
    def _request(
        self,
        method_name: str,
        http_method: str,
        path: str,
        params: dict[str, Any],
        *,
        personal: bool = False,
        write: bool = False,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """One logical API call with retries. ``method_name`` is e.g. 'videos.list'."""
        params = {k: v for k, v in params.items() if v is not None}
        refreshed = False
        attempts = 0
        while True:
            headers: dict[str, str] = {"Accept": "application/json"}
            query = dict(params)
            if personal or write or not self.settings.api_key:
                if not personal and not write and not self.auth.is_authorized():
                    raise YtMcpError(
                        "CONFIG_ERROR",
                        "No YouTube API key is configured and no Google sign-in exists.",
                        "Set YT_MCP_API_KEY in the MCP client config, or call auth_start.",
                    )
                headers["Authorization"] = f"Bearer {self.auth.access_token(write=write)}"
            else:
                query["key"] = self.settings.api_key
            try:
                resp = self.http.request(
                    http_method, path, params=query, headers=headers, json=json_body
                )
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                kind = "timeout" if isinstance(exc, httpx.TimeoutException) else "connection"
                if attempts < self.settings.http_max_retries:
                    attempts += 1
                    self.sleep(0.5 * attempts)
                    continue
                raise network_error(kind) from None
            self.meter.record(method_name)  # request reached YouTube -> counts toward quota
            if 200 <= resp.status_code < 300:
                return resp.json() if resp.content else {}
            body = _safe_json(resp)
            err = api_error(resp.status_code, body)
            if err.code == "QUOTA_EXCEEDED":
                self.meter.mark_exhausted()
            if err.code == "AUTH_EXPIRED" and not refreshed and "Authorization" in headers:
                refreshed = True
                self.auth.refresh()  # raises AUTH_EXPIRED itself if refresh is rejected
                continue
            if err.transient and attempts < self.settings.http_max_retries:
                attempts += 1
                self.sleep(0.5 * attempts)
                continue
            log.info("YouTube API error %s on %s", err.details.get("reason"), method_name)
            raise err

    def _paged(
        self, method_name: str, path: str, params: dict[str, Any], max_results: int, **kw
    ) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        token = None
        while len(items) < max_results:
            page = self._request(
                method_name,
                "GET",
                path,
                {**params, "maxResults": min(50, max_results - len(items)), "pageToken": token},
                **kw,
            )
            items.extend(page.get("items", []))
            token = page.get("nextPageToken")
            if not token:
                break
        return items[:max_results]

    # ---- public data -----------------------------------------------------------------
    def get_videos(self, ids: list[str]) -> list[Video]:
        out: list[Video] = []
        for batch in chunks(dedupe(ids)):
            data = self._request(
                "videos.list", "GET", "/videos", {"part": VIDEO_PARTS, "id": ",".join(batch)}
            )
            out.extend(parse_video(item) for item in data.get("items", []))
        return out

    def search_videos(
        self, query: str, max_results: int, relevance_language: str | None = None
    ) -> list[str]:
        items = self._paged(
            "search.list",
            "/search",
            {
                "part": "snippet",
                "type": "video",
                "q": query,
                "relevanceLanguage": relevance_language,
                "safeSearch": "moderate",
            },
            max_results,
        )
        return dedupe([(i.get("id") or {}).get("videoId", "") for i in items])

    def search_channels(self, query: str, max_results: int) -> list[str]:
        items = self._paged(
            "search.list",
            "/search",
            {"part": "snippet", "type": "channel", "q": query},
            max_results,
        )
        return dedupe([(i.get("id") or {}).get("channelId", "") for i in items])

    def get_channels(self, ids: list[str]) -> list[Channel]:
        out: list[Channel] = []
        for batch in chunks(dedupe(ids)):
            data = self._request(
                "channels.list", "GET", "/channels", {"part": CHANNEL_PARTS, "id": ",".join(batch)}
            )
            out.extend(parse_channel(item) for item in data.get("items", []))
        return out

    def resolve_channel(self, ref: ChannelRef) -> str | None:
        if ref.kind == "id":
            return ref.value
        params: dict[str, Any] = {"part": "id"}
        if ref.kind == "handle":
            params["forHandle"] = ref.value
        else:
            params["forUsername"] = ref.value
        data = self._request("channels.list", "GET", "/channels", params)
        items = data.get("items", [])
        return items[0]["id"] if items else None

    def get_playlist_items(
        self, playlist_id: str, max_results: int, personal: bool = False
    ) -> list[PlaylistItem]:
        items = self._paged(
            "playlistItems.list",
            "/playlistItems",
            {"part": "snippet,contentDetails", "playlistId": playlist_id},
            max_results,
            personal=personal,
        )
        return [parse_playlist_item(i) for i in items]

    # ---- personal data ---------------------------------------------------------------
    def get_liked_videos(self, max_results: int) -> list[Video]:
        items = self._paged(
            "videos.list",
            "/videos",
            {"part": VIDEO_PARTS, "myRating": "like"},
            max_results,
            personal=True,
        )
        return [parse_video(i) for i in items]

    def get_subscriptions(self, max_results: int) -> list[Subscription]:
        items = self._paged(
            "subscriptions.list",
            "/subscriptions",
            {"part": "snippet", "mine": "true", "order": "relevance"},
            max_results,
            personal=True,
        )
        return [parse_subscription(i) for i in items]

    def get_my_playlists(self, max_results: int) -> list[Playlist]:
        items = self._paged(
            "playlists.list",
            "/playlists",
            {"part": "snippet,contentDetails,status", "mine": "true"},
            max_results,
            personal=True,
        )
        return [parse_playlist(i) for i in items]

    def get_my_channel_id(self) -> str | None:
        data = self._request(
            "channels.list", "GET", "/channels", {"part": "id", "mine": "true"}, personal=True
        )
        items = data.get("items", [])
        return items[0]["id"] if items else None

    # ---- writes ----------------------------------------------------------------------
    def insert_playlist(self, title: str, description: str, privacy: str) -> str:
        data = self._request(
            "playlists.insert",
            "POST",
            "/playlists",
            {"part": "snippet,status"},
            write=True,
            json_body={
                "snippet": {"title": title, "description": description},
                "status": {"privacyStatus": privacy},
            },
        )
        return data["id"]

    def insert_playlist_item(self, playlist_id: str, video_id: str, position: int) -> None:
        self._request(
            "playlistItems.insert",
            "POST",
            "/playlistItems",
            {"part": "snippet"},
            write=True,
            json_body={
                "snippet": {
                    "playlistId": playlist_id,
                    "position": position,
                    "resourceId": {"kind": "youtube#video", "videoId": video_id},
                }
            },
        )


def _safe_json(resp: httpx.Response) -> dict[str, Any]:
    try:
        data = resp.json()
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}
