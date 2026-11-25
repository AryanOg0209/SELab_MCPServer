"""Map YouTube Data API error responses to YtMcpError (SRS 3.4, FR-8.1, TQ-4).

Reference: https://developers.google.com/youtube/v3/docs/errors
"""

from __future__ import annotations

from typing import Any

from ..errors import YtMcpError

TRANSIENT_REASONS = {"rateLimitExceeded", "userRateLimitExceeded", "backendError", "internalError"}


def api_error(status: int, body: dict[str, Any] | None) -> YtMcpError:
    err = (body or {}).get("error", {}) if isinstance(body, dict) else {}
    errors = err.get("errors") or [{}]
    reason = errors[0].get("reason", "") if isinstance(errors[0], dict) else ""
    # Google sometimes reports scope problems only in error.status / details.
    status_text = err.get("status", "")
    details = {"http_status": status, "reason": reason or status_text or "unknown"}

    if reason == "quotaExceeded":
        return YtMcpError(
            "QUOTA_EXCEEDED",
            "YouTube reports that the daily API quota is exhausted.",
            "Wait for the quota reset at midnight Pacific Time; cached results still work.",
            details,
        )
    if status == 429 or reason in ("rateLimitExceeded", "userRateLimitExceeded"):
        return YtMcpError(
            "RATE_LIMITED",
            "YouTube is rate limiting requests.",
            "Wait a minute and try again.",
            details,
            transient=True,
        )
    if reason == "youtubeSignupRequired":
        return no_channel_error(details)
    if (
        reason in ("insufficientPermissions",)
        or status_text == "PERMISSION_DENIED"
        and ("scope" in str(err.get("message", "")).lower())
    ):
        return YtMcpError(
            "INSUFFICIENT_SCOPE",
            "The signed-in Google account has not granted the permission this action needs.",
            "Call auth_start with scopes='read_write' and approve the requested access.",
            details,
        )
    if status == 401 or reason in ("authError", "unauthorized"):
        return YtMcpError(
            "AUTH_EXPIRED",
            "The Google sign-in has expired or was revoked.",
            "Call auth_start to sign in again.",
            details,
        )
    if status == 404 or reason in ("videoNotFound", "playlistNotFound", "channelNotFound"):
        return YtMcpError(
            "NOT_FOUND",
            "The requested YouTube resource was not found or is private.",
            "Check the ID and try another public resource.",
            details,
        )
    if reason in ("keyInvalid", "keyExpired") or (status == 400 and "API key" in str(err)):
        return YtMcpError(
            "CONFIG_ERROR",
            "The configured YouTube API key was rejected.",
            "Check YT_MCP_API_KEY in your MCP client configuration (never commit it).",
            details,
        )
    if status in (403,):
        return YtMcpError(
            "FORBIDDEN",
            "YouTube refused this request.",
            "The resource may be private or restricted; try another one.",
            details,
        )
    if status >= 500 or reason in TRANSIENT_REASONS:
        return YtMcpError(
            "API_UNAVAILABLE",
            "YouTube returned a temporary server error.",
            "Try again in a moment.",
            details,
            transient=True,
        )
    return YtMcpError(
        "API_ERROR",
        f"YouTube returned HTTP {status}.",
        "Check the request parameters and try again.",
        details,
    )


def no_channel_error(details: dict[str, Any] | None = None) -> YtMcpError:
    return YtMcpError(
        "NO_CHANNEL",
        "The signed-in Google account has no YouTube channel, so it cannot own playlists.",
        "Create a YouTube channel for this account at https://www.youtube.com/create_channel "
        "and then retry create_playlist.",
        details or {"reason": "youtubeSignupRequired"},
    )


def network_error(kind: str) -> YtMcpError:
    return YtMcpError(
        "NETWORK_ERROR",
        f"Could not reach YouTube ({kind}) after retries.",
        "Check your internet connection and try again.",
        {"kind": kind},
        transient=True,
    )
