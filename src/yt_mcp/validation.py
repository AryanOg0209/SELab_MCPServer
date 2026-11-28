"""Input validation for every tool parameter (FR-1.1, FR-2.1, FR-5.1, FR-8.1, NFR-6).

Validation happens in the MCP adapter *before* any service or provider call, so malformed
input never costs quota.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import parse_qs, unquote, urlparse

from .errors import invalid_channel_ref, invalid_input, invalid_video_ref

VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
CHANNEL_ID_RE = re.compile(r"^UC[A-Za-z0-9_-]{22}$")
USERNAME_RE = re.compile(r"^[A-Za-z0-9]{1,100}$")
LANGUAGE_RE = re.compile(r"^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})?$")
PROPOSAL_ID_RE = re.compile(r"^[a-f0-9]{32}$")
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")

_YT_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
}
_SHORT_HOSTS = {"youtu.be", "www.youtu.be"}
_MAX_REF_LEN = 300


def _as_url(raw: str):
    text = raw if "://" in raw else "https://" + raw
    return urlparse(text)


def parse_video_ref(value: object) -> str:
    """Return the 11-character video ID from a URL or a bare ID (FR-1.1)."""
    if not isinstance(value, str):
        raise invalid_video_ref(str(value))
    raw = value.strip()
    if not raw or len(raw) > _MAX_REF_LEN:
        raise invalid_video_ref(raw)
    if VIDEO_ID_RE.match(raw):
        return raw
    looks_like_url = "/" in raw or "." in raw
    if not looks_like_url:
        raise invalid_video_ref(raw)
    try:
        url = _as_url(raw)
        host = (url.hostname or "").lower()
    except ValueError:
        raise invalid_video_ref(raw) from None
    if url.scheme not in ("http", "https"):
        raise invalid_video_ref(raw)
    candidate = None
    if host in _SHORT_HOSTS:
        candidate = url.path.lstrip("/").split("/")[0]
    elif host in _YT_HOSTS:
        parts = [p for p in url.path.split("/") if p]
        if parts[:1] == ["watch"]:
            candidate = (parse_qs(url.query).get("v") or [None])[0]
        elif len(parts) >= 2 and parts[0] in ("shorts", "embed", "live", "v"):
            candidate = parts[1]
    if candidate and VIDEO_ID_RE.match(candidate):
        return candidate
    raise invalid_video_ref(raw)


@dataclass(frozen=True)
class ChannelRef:
    kind: str  # "id" | "handle" | "username"
    value: str


def _valid_handle(value: str) -> bool:
    handle = value.removeprefix("@")
    separators = "._-·"
    if not 1 <= len(handle) <= 30 or handle[0] in separators or handle[-1] in separators:
        return False
    ascii_only = handle.isascii()
    if ascii_only and len(handle) < 3:
        return False
    return all(ch in separators or unicodedata.category(ch)[0] in "LMN" for ch in handle)


def parse_channel_ref(value: object) -> ChannelRef:
    """Accept channel URLs, IDs and handles (FR-2.1)."""
    if not isinstance(value, str):
        raise invalid_channel_ref(str(value))
    raw = value.strip()
    if not raw or len(raw) > _MAX_REF_LEN:
        raise invalid_channel_ref(raw)
    if CHANNEL_ID_RE.match(raw):
        return ChannelRef("id", raw)
    if raw.startswith("@") and _valid_handle(raw):
        return ChannelRef("handle", raw)
    if "/" in raw or raw.lower().startswith(("youtube.com", "www.youtube.com", "m.youtube.com")):
        try:
            url = _as_url(raw)
        except ValueError:
            raise invalid_channel_ref(raw) from None
        host = (url.hostname or "").lower()
        if url.scheme not in ("http", "https") or host not in _YT_HOSTS:
            raise invalid_channel_ref(raw)
        parts = [p for p in url.path.split("/") if p]
        if not parts:
            raise invalid_channel_ref(raw)
        try:
            head = unquote(parts[0], errors="strict")
        except UnicodeError:
            raise invalid_channel_ref(raw) from None
        if head == "channel" and len(parts) >= 2 and CHANNEL_ID_RE.match(parts[1]):
            return ChannelRef("id", parts[1])
        if head.startswith("@") and _valid_handle(head):
            return ChannelRef("handle", head)
        if head == "user" and len(parts) >= 2 and USERNAME_RE.match(parts[1]):
            return ChannelRef("username", parts[1])
        if head == "c":
            err = invalid_channel_ref(raw)
            err.message = "Custom /c/ URLs cannot be resolved through the official API."
            err.next_action = "Open the channel and copy its @handle or /channel/UC... URL instead."
            raise err
        raise invalid_channel_ref(raw)
    if _valid_handle(raw):  # bare handle without "@"
        return ChannelRef("handle", "@" + raw)
    raise invalid_channel_ref(raw)


def require_int(name: str, value: object, lo: int, hi: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise invalid_input(name, "must be an integer")
    if not lo <= value <= hi:
        raise invalid_input(
            name, f"must be between {lo} and {hi}", f"Use a value from {lo} to {hi}."
        )
    return value


def require_text(name: str, value: object, min_len: int = 1, max_len: int = 200) -> str:
    if not isinstance(value, str):
        raise invalid_input(name, "must be a string")
    text = " ".join(value.split())  # collapse whitespace / strip control characters
    if not min_len <= len(text) <= max_len:
        raise invalid_input(name, f"length must be {min_len}-{max_len} characters")
    return text


def optional_language(value: object) -> str | None:
    if value is None or value == "":
        return None
    if not isinstance(value, str) or not LANGUAGE_RE.match(value.strip()):
        raise invalid_input("language", "must be a language code such as 'en', 'hi' or 'pt-BR'")
    return value.strip()


def require_choice(name: str, value: object, choices: tuple[str, ...]) -> str:
    if not isinstance(value, str) or value not in choices:
        raise invalid_input(name, f"must be one of {', '.join(choices)}")
    return value


def require_proposal_id(value: object) -> str:
    if not isinstance(value, str) or not PROPOSAL_ID_RE.match(value):
        raise invalid_input("proposal_id", "must be the proposal_id returned by propose_playlist")
    return value


def require_proposal_hash(value: object) -> str:
    if not isinstance(value, str) or not SHA256_RE.match(value):
        raise invalid_input(
            "proposal_hash", "must be the proposal_hash returned by propose_playlist"
        )
    return value
