"""Live provider: official YouTube Data API v3 over HTTPS (FR-7.1, NFR-1, NFR-8).

* Timeout of 10 s per request and at most 2 retries for transient errors (NFR-1).
* Every dispatched attempt is charged before sending it to YouTube (FR-7.2).
* Public reads use the API key when configured, otherwise the OAuth token.
* No scraping and no unofficial endpoints: only ``https://www.googleapis.com/youtube/v3``.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from concurrent.futures import Future
from contextlib import contextmanager
from contextvars import ContextVar
from threading import BoundedSemaphore, Thread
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
_HTTP_SLOTS = BoundedSemaphore(8)


def _uncertain_write() -> YtMcpError:
    return YtMcpError(
        "WRITE_OUTCOME_UNKNOWN",
        "YouTube may have applied the write before its result could be verified.",
        "Retry the same confirmed proposal to check its remote state.",
    )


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
        self._write_token: ContextVar[str | None] = ContextVar("write_token", default=None)

    @contextmanager
    def write_session(self):
        """Use the same OAuth identity for the channel check and every confirmed write."""
        token = self._write_token.set(self.auth.access_token(write=True))
        try:
            yield
        finally:
            self._write_token.reset(token)

    def _send(self, method_name: str, retry: bool, http_method: str, path: str, **kwargs):
        # The synchronous HTTP client's timeout is per phase. Bound the caller's wait
        # for the complete response as well, including slow response bodies.
        timeout = self.settings.http_timeout_seconds
        if not _HTTP_SLOTS.acquire(blocking=False):
            raise YtMcpError(
                "NETWORK_BUSY", "YouTube requests are still finishing.", "Retry shortly."
            )
        future: Future[httpx.Response] = Future()

        def send() -> None:
            try:
                response = self.http.request(http_method, path, timeout=timeout, **kwargs)
            except Exception as exc:
                future.set_exception(exc)
            else:
                future.set_result(response)
            finally:
                _HTTP_SLOTS.release()

        try:
            self.meter.record(method_name, retry=retry)
            Thread(target=send, daemon=True).start()
        except BaseException:
            _HTTP_SLOTS.release()
            raise
        try:
            return future.result(timeout=timeout)
        except TimeoutError as exc:
            raise httpx.ReadTimeout("YouTube request exceeded its overall deadline") from exc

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
        write_token = self._write_token.get()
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
                bearer = write_token or self.auth.access_token(write=write)
                headers["Authorization"] = f"Bearer {bearer}"
            else:
                query["key"] = self.settings.api_key
            try:
                resp = self._send(
                    method_name,
                    bool(attempts),
                    http_method,
                    path,
                    params=query,
                    headers=headers,
                    json=json_body,
                )
            except httpx.TransportError as exc:
                if write:
                    raise _uncertain_write() from None
                kind = "timeout" if isinstance(exc, httpx.TimeoutException) else "connection"
                if attempts < self.settings.http_max_retries:
                    attempts += 1
                    self.sleep(0.5 * attempts)
                    continue
                raise network_error(kind) from None
            if 200 <= resp.status_code < 300:
                try:
                    return resp.json() if resp.content else {}
                except ValueError:
                    if write:
                        raise _uncertain_write() from None
                    raise
            body = _safe_json(resp)
            err = api_error(resp.status_code, body)
            if err.code == "QUOTA_EXCEEDED":
                self.meter.mark_exhausted()
            if write and (resp.status_code >= 500 or err.code == "API_UNAVAILABLE"):
                raise _uncertain_write()
            if (
                not write
                and not write_token
                and err.code == "AUTH_EXPIRED"
                and not refreshed
                and "Authorization" in headers
                and attempts < self.settings.http_max_retries
            ):
                refreshed = True
                self.auth.refresh()
                attempts += 1
                continue
            if not write and err.transient and attempts < self.settings.http_max_retries:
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
        seen_tokens: set[str] = set()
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
            if not token or token in seen_tokens:
                break
            seen_tokens.add(token)
        return items[:max_results]

    # ---- public data -----------------------------------------------------------------
    def get_videos(self, ids: list[str], *, personal: bool = False) -> list[Video]:
        out: list[Video] = []
        for batch in chunks(dedupe(ids)):
            data = self._request(
                "videos.list",
                "GET",
                "/videos",
                {"part": VIDEO_PARTS, "id": ",".join(batch)},
                personal=personal,
            )
            videos = (parse_video(item) for item in data.get("items", []))
            out.extend(
                video
                for video in videos
                if personal or video.privacy_status in ("public", "unlisted")
            )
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
        if not isinstance(data, dict) or not data.get("id"):
            raise _uncertain_write()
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
