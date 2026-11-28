"""Error model shared by every layer (FR-8.1, SRS 3.1, SRS 3.4).

Every failure the user can see is a ``YtMcpError`` with:
  * ``code``        - stable machine-readable identifier (documented in docs/tool-reference.md)
  * ``message``     - short human-readable explanation
  * ``next_action`` - what the user / AI client should do next (SRS 3.1)

Tools never let raw exceptions escape; ``server.py`` converts errors into
``{"ok": false, "error": {...}}`` envelopes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class YtMcpError(Exception):
    code: str
    message: str
    next_action: str = ""
    details: dict[str, Any] = field(default_factory=dict)
    transient: bool = False  # True when a retry might succeed (NFR-1)

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"{self.code}: {self.message}"

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "code": self.code,
            "message": self.message,
            "next_action": self.next_action,
        }
        if self.details:
            out["details"] = self.details
        return out


# ---- Factory helpers: one place to keep wording consistent -------------------------------


def invalid_input(field_name: str, problem: str, hint: str = "") -> YtMcpError:
    return YtMcpError(
        code="INVALID_INPUT",
        message=f"Invalid value for '{field_name}': {problem}",
        next_action=hint or f"Correct '{field_name}' and call the tool again.",
        details={"field": field_name},
    )


def invalid_video_ref(value: str) -> YtMcpError:
    return YtMcpError(
        code="INVALID_VIDEO_REFERENCE",
        message=f"'{_clip(value)}' is not a valid YouTube video URL or 11-character video ID.",
        next_action="Pass a URL such as https://www.youtube.com/watch?v=VIDEO_ID or the 11-character ID.",
    )


def invalid_channel_ref(value: str) -> YtMcpError:
    return YtMcpError(
        code="INVALID_CHANNEL_REFERENCE",
        message=f"'{_clip(value)}' is not a recognised channel URL, @handle or channel ID.",
        next_action="Pass a channel URL (youtube.com/@handle or youtube.com/channel/UC...), "
        "an @handle, or a 24-character channel ID starting with UC.",
    )


def video_not_found(video_id: str) -> YtMcpError:
    return YtMcpError(
        code="VIDEO_NOT_FOUND",
        message=f"Video {video_id} does not exist, was deleted, or is private.",
        next_action="Check the link, or choose a public video.",
        details={"video_id": video_id},
    )


def channel_not_found(ref: str) -> YtMcpError:
    return YtMcpError(
        code="CHANNEL_NOT_FOUND",
        message=f"Channel '{_clip(ref)}' could not be resolved.",
        next_action="Check the handle or use the channel ID (UC...) from the channel's URL.",
    )


def quota_budget_exceeded(
    needed: dict[str, int], remaining: dict[str, int], *, dispatch: bool = False
) -> YtMcpError:
    message = (
        "The next YouTube API call would exceed the remaining quota budget and was not sent."
        if dispatch
        else "This request would exceed the remaining YouTube quota budget, "
        "so it was rejected before any API call."
    )
    return YtMcpError(
        code="QUOTA_BUDGET_EXCEEDED",
        message=message,
        next_action="Try a smaller request (fewer candidates / shorter playlist) or wait for "
        "the daily quota reset (midnight Pacific Time). See get_server_status.",
        details={"estimated_cost": needed, "remaining": remaining},
    )


def _clip(value: str, limit: int = 80) -> str:
    value = str(value)
    return value if len(value) <= limit else value[:limit] + "..."
