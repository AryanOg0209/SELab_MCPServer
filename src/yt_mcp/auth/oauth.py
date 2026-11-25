"""Google OAuth 2.0 for installed apps: loopback redirect + PKCE (FR-6.1, NFR-5, ADR-002).

Flow started by the ``auth_start`` tool:
  1. Create a PKCE verifier/challenge and a random ``state``.
  2. Start a one-shot HTTP listener on ``127.0.0.1:<random port>`` (loopback redirect).
  3. Return the Google consent URL; the AI client shows it to the user.
  4. Google redirects to the listener with ``code`` + ``state``; we verify ``state`` and
     exchange the code (with the PKCE verifier) for tokens, stored by ``TokenStore``.

Refresh: when the access token is near expiry it is refreshed. ``invalid_grant`` (token
revoked by the user, or the 7-day refresh-token expiry of apps in Google "Testing" mode)
deletes the stored token (NFR-7) and returns AUTH_EXPIRED with re-authorisation guidance.
"""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import secrets
import threading
import time
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse

import httpx

from ..config import Settings
from ..errors import YtMcpError
from . import (
    READ_SCOPES,
    SCOPE_SETS,
    WRITE_SCOPES,
    auth_expired,
    auth_required,
    insufficient_scope,
)
from .tokens import TokenStore

log = logging.getLogger("yt_mcp.auth")

AUTH_URI = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URI = "https://oauth2.googleapis.com/token"  # noqa: S105 - public endpoint, not a secret
REVOKE_URI = "https://oauth2.googleapis.com/revoke"
FLOW_TIMEOUT_SECONDS = 300


def short_scope(scope: str) -> str:
    return scope.rsplit("/", 1)[-1]


def pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)[:96]
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return verifier, challenge


def config_missing() -> YtMcpError:
    return YtMcpError(
        "CONFIG_ERROR",
        "Google OAuth client credentials are not configured.",
        "Download an OAuth client (Desktop app) JSON from Google Cloud and set "
        "YT_MCP_CLIENT_SECRETS to its path in your MCP client config (never commit the file).",
    )


class GoogleOAuth:
    mode = "live"

    def __init__(self, settings: Settings, http: httpx.Client | None = None, clock=time.time):
        self.settings = settings
        self.store = TokenStore(settings.token_path)
        self.http = http or httpx.Client(timeout=settings.http_timeout_seconds)
        self.clock = clock
        self._lock = threading.Lock()
        self._pending: dict[str, Any] | None = None
        self.last_error: str | None = None

    # ---- client secrets --------------------------------------------------------------
    def _client(self) -> dict[str, str]:
        path: Path | None = self.settings.client_secrets_file
        if not path or not Path(path).exists():
            raise config_missing()
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        block = data.get("installed") or data.get("web") or {}
        if not block.get("client_id"):
            raise config_missing()
        return block

    # ---- status ----------------------------------------------------------------------
    def granted_scopes(self) -> set[str]:
        token = self.store.load() or {}
        return set(token.get("scopes", []))

    def is_authorized(self) -> bool:
        return self.store.load() is not None

    def status(self) -> dict[str, Any]:
        token = self.store.load()
        scopes = set(token.get("scopes", [])) if token else set()
        expires = token.get("expires_at") if token else None
        return {
            "client_secrets_configured": bool(
                self.settings.client_secrets_file
                and Path(self.settings.client_secrets_file).exists()
            ),
            "authorized": token is not None,
            "scopes": sorted(short_scope(s) for s in scopes),
            "can_read_account": bool(scopes & READ_SCOPES),
            "can_create_playlists": bool(scopes & WRITE_SCOPES),
            "access_token_expires_at": (
                datetime.fromtimestamp(expires, tz=UTC).isoformat() if expires else None
            ),
            "token_file_permissions_ok": self.store.permissions_ok(),
            "pending_authorization": bool(self._pending and not self._pending.get("done")),
            "last_error": self.last_error,
        }

    # ---- checks used by services -------------------------------------------------------
    def require(self, write: bool = False) -> None:
        token = self.store.load()
        if token is None:
            raise auth_required(write)
        scopes = set(token.get("scopes", []))
        needed = WRITE_SCOPES if write else READ_SCOPES
        if not scopes & needed:
            raise insufficient_scope(write)

    def access_token(self, write: bool = False) -> str:
        self.require(write)
        token = self.store.load() or {}
        if float(token.get("expires_at", 0)) - 60 <= self.clock():
            token = self.refresh()
        return token["access_token"]

    def refresh(self) -> dict[str, Any]:
        with self._lock:
            token = self.store.load()
            if not token or not token.get("refresh_token"):
                self.store.delete()
                raise auth_expired()
            client = self._client()
            try:
                resp = self.http.post(
                    client.get("token_uri", TOKEN_URI),
                    data={
                        "grant_type": "refresh_token",
                        "refresh_token": token["refresh_token"],
                        "client_id": client["client_id"],
                        "client_secret": client.get("client_secret", ""),
                    },
                )
            except httpx.HTTPError as exc:
                raise YtMcpError(
                    "NETWORK_ERROR",
                    "Could not reach Google to refresh the sign-in.",
                    "Check your connection and retry.",
                    transient=True,
                ) from exc
            if resp.status_code != 200:
                body = _json(resp)
                if body.get("error") in (
                    "invalid_grant",
                    "unauthorized_client",
                ) or resp.status_code in (
                    400,
                    401,
                ):
                    self.store.delete()  # NFR-7: revoked/expired -> delete stored tokens
                    self.last_error = "refresh_failed"
                    log.info("OAuth refresh rejected (%s); stored token deleted", body.get("error"))
                    raise auth_expired()
                raise YtMcpError(
                    "API_UNAVAILABLE",
                    "Google token endpoint error.",
                    "Retry shortly.",
                    transient=True,
                )
            body = resp.json()
            token["access_token"] = body["access_token"]
            token["expires_at"] = self.clock() + int(body.get("expires_in", 3600))
            if body.get("refresh_token"):
                token["refresh_token"] = body["refresh_token"]
            if body.get("scope"):
                token["scopes"] = body["scope"].split()
            self.store.save(token)
            return token

    # ---- interactive sign-in ---------------------------------------------------------
    def start(self, scopes: str = "read") -> dict[str, Any]:
        client = self._client()
        verifier, challenge = pkce_pair()
        state = secrets.token_urlsafe(24)
        server = HTTPServer(("127.0.0.1", 0), _make_handler(self))
        redirect_uri = f"http://127.0.0.1:{server.server_address[1]}/callback"
        self._pending = {
            "state": state,
            "verifier": verifier,
            "redirect_uri": redirect_uri,
            "done": False,
            "deadline": self.clock() + FLOW_TIMEOUT_SECONDS,
        }
        params = {
            "client_id": client["client_id"],
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": " ".join(SCOPE_SETS[scopes]),
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "access_type": "offline",
            "include_granted_scopes": "true",
            "prompt": "select_account consent",  # always let the user pick the account/channel
        }
        thread = threading.Thread(target=self._serve, args=(server,), daemon=True)
        thread.start()
        return {
            "authorization_url": f"{client.get('auth_uri', AUTH_URI)}?{urlencode(params)}",
            "redirect_uri": redirect_uri,
            "requested_scopes": [short_scope(s) for s in SCOPE_SETS[scopes]],
            "expires_in_seconds": FLOW_TIMEOUT_SECONDS,
            "next_action": "Open authorization_url in a browser, approve access, then call "
            "get_server_status to confirm the sign-in.",
        }

    def _serve(self, server: HTTPServer) -> None:
        server.timeout = 1.0
        try:
            while self._pending and not self._pending["done"]:
                if self.clock() > self._pending["deadline"]:
                    self.last_error = "authorization_timed_out"
                    break
                server.handle_request()
        finally:
            server.server_close()

    def complete_authorization(self, code: str, state: str) -> None:
        """Exchange an authorization code. Separate method so it can be unit-tested."""
        pending = self._pending
        if not pending or not secrets.compare_digest(state, pending["state"]):
            self.last_error = "state_mismatch"
            raise YtMcpError("AUTH_FAILED", "OAuth state mismatch.", "Call auth_start again.")
        client = self._client()
        resp = self.http.post(
            client.get("token_uri", TOKEN_URI),
            data={
                "grant_type": "authorization_code",
                "code": code,
                "client_id": client["client_id"],
                "client_secret": client.get("client_secret", ""),
                "code_verifier": pending["verifier"],
                "redirect_uri": pending["redirect_uri"],
            },
        )
        if resp.status_code != 200:
            self.last_error = "code_exchange_failed"
            raise YtMcpError(
                "AUTH_FAILED", "Google rejected the sign-in.", "Call auth_start again."
            )
        body = resp.json()
        previous = self.store.load() or {}
        self.store.save(
            {
                "access_token": body["access_token"],
                "refresh_token": body.get("refresh_token") or previous.get("refresh_token"),
                "expires_at": self.clock() + int(body.get("expires_in", 3600)),
                "scopes": body.get("scope", "").split(),
            }
        )
        pending["done"] = True
        self.last_error = None

    def revoke(self) -> dict[str, Any]:
        token = self.store.load()
        remote = False
        if token:
            try:
                resp = self.http.post(
                    REVOKE_URI,
                    data={"token": token.get("refresh_token") or token.get("access_token", "")},
                )
                remote = resp.status_code == 200
            except httpx.HTTPError:
                remote = False
        deleted = self.store.delete()
        return {"revoked_at_google": remote, "local_tokens_deleted": deleted or token is None}


def _json(resp: httpx.Response) -> dict[str, Any]:
    try:
        data = resp.json()
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}


def _make_handler(auth: GoogleOAuth):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 - http.server API
            query = parse_qs(urlparse(self.path).query)
            code = (query.get("code") or [""])[0]
            state = (query.get("state") or [""])[0]
            ok = False
            if code and state:
                try:
                    auth.complete_authorization(code, state)
                    ok = True
                except YtMcpError:
                    ok = False
            else:
                auth.last_error = (query.get("error") or ["missing_code"])[0]
            self.send_response(200 if ok else 400)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            msg = (
                "Signed in to YT-MCP. You can close this tab and return to your AI client."
                if ok
                else "Sign-in failed. Return to your AI client and call auth_start again."
            )
            self.wfile.write(f"<html><body><p>{msg}</p></body></html>".encode())

        def log_message(self, *args):  # keep stdout/stderr clean; never log the code
            return

    return Handler
