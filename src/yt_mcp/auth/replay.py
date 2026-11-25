"""Replay-mode authorisation (fixtures only, no Google calls).

Lets tests and demos exercise OAuth-dependent paths deterministically. The state is chosen
with ``YT_MCP_REPLAY_AUTH``:
  granted    - read + write scopes, account has a channel (default)
  readonly   - read scope only
  none       - not signed in
  no_channel - read + write scopes, but the account has no YouTube channel (FR-6.2)
  expired    - the stored token has expired/been revoked (FR-6.1)
"""

from __future__ import annotations

from typing import Any

from . import SCOPE_READONLY, SCOPE_WRITE, auth_expired, auth_required, insufficient_scope

STATES = ("granted", "readonly", "none", "no_channel", "expired")


class ReplayAuth:
    mode = "replay"

    def __init__(self, state: str = "granted"):
        if state not in STATES:
            raise ValueError(f"YT_MCP_REPLAY_AUTH must be one of {STATES}")
        self.state = state

    @property
    def has_channel(self) -> bool:
        return self.state != "no_channel"

    def _scopes(self) -> set[str]:
        if self.state in ("granted", "no_channel"):
            return {SCOPE_READONLY, SCOPE_WRITE}
        if self.state == "readonly":
            return {SCOPE_READONLY}
        return set()

    def is_authorized(self) -> bool:
        return self.state not in ("none", "expired")

    def require(self, write: bool = False) -> None:
        if self.state == "none":
            raise auth_required(write)
        if self.state == "expired":
            raise auth_expired()
        if write and SCOPE_WRITE not in self._scopes():
            raise insufficient_scope(write)

    def access_token(self, write: bool = False) -> str:
        self.require(write)
        return "replay-token-not-a-secret"

    def refresh(self) -> dict[str, Any]:
        if self.state == "expired":
            self.state = "none"
            raise auth_expired()
        return {}

    def status(self) -> dict[str, Any]:
        scopes = self._scopes()
        return {
            "client_secrets_configured": False,
            "authorized": self.is_authorized(),
            "scopes": sorted(s.rsplit("/", 1)[-1] for s in scopes),
            "can_read_account": self.is_authorized(),
            "can_create_playlists": self.is_authorized() and SCOPE_WRITE in scopes,
            "simulated": True,
            "replay_state": self.state,
        }

    def start(self, scopes: str = "read") -> dict[str, Any]:
        self.state = "granted" if scopes == "read_write" else "readonly"
        return {
            "authorization_url": None,
            "simulated": True,
            "requested_scopes": ["youtube.readonly"]
            + (["youtube"] if scopes == "read_write" else []),
            "next_action": "Replay mode: sign-in simulated with fixture account. "
            "Set YT_MCP_MODE=live for real Google sign-in.",
        }

    def revoke(self) -> dict[str, Any]:
        self.state = "none"
        return {"revoked_at_google": False, "local_tokens_deleted": True, "simulated": True}
