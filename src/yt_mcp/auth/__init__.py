"""Google OAuth 2.0 support (FR-6.1, FR-6.2, NFR-5, NFR-7, ADR-002)."""

from __future__ import annotations

from ..errors import YtMcpError

SCOPE_READONLY = "https://www.googleapis.com/auth/youtube.readonly"
SCOPE_WRITE = "https://www.googleapis.com/auth/youtube"  # ADR-002 (narrower than force-ssl)
SCOPE_FORCE_SSL = "https://www.googleapis.com/auth/youtube.force-ssl"

READ_SCOPES = {SCOPE_READONLY, SCOPE_WRITE, SCOPE_FORCE_SSL}
WRITE_SCOPES = {SCOPE_WRITE, SCOPE_FORCE_SSL}

SCOPE_SETS = {
    "read": [SCOPE_READONLY],
    "read_write": [SCOPE_READONLY, SCOPE_WRITE],
}


def auth_required(write: bool) -> YtMcpError:
    return YtMcpError(
        "AUTH_REQUIRED",
        "This action needs you to sign in with Google first.",
        f"Call auth_start with scopes='{'read_write' if write else 'read'}' and open the "
        "returned link to approve access.",
    )


def insufficient_scope(write: bool) -> YtMcpError:
    return YtMcpError(
        "INSUFFICIENT_SCOPE",
        "Your Google sign-in does not include permission to "
        + ("create playlists." if write else "read your YouTube account data."),
        f"Call auth_start with scopes='{'read_write' if write else 'read'}' to grant it.",
    )


def auth_expired() -> YtMcpError:
    return YtMcpError(
        "AUTH_EXPIRED",
        "Your Google sign-in has expired or was revoked, so the stored token was deleted.",
        "Call auth_start to sign in again. (While the Google OAuth app is in Testing mode, "
        "refresh tokens expire after 7 days, so re-authorisation is expected weekly.)",
    )
