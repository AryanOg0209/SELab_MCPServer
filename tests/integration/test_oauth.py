"""TQ-2 / FR-6.1 / NFR-5 / NFR-7: Google OAuth flow with a mocked token endpoint."""

import base64
import hashlib
import json
import os
import stat
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from yt_mcp.auth import SCOPE_READONLY, SCOPE_WRITE
from yt_mcp.auth.oauth import GoogleOAuth, pkce_pair
from yt_mcp.config import Settings
from yt_mcp.errors import YtMcpError


@pytest.fixture
def secrets_file(tmp_path):
    path = tmp_path / "client_secret_test.json"
    path.write_text(
        json.dumps({"installed": {"client_id": "test-client.apps.example", "client_secret": "x"}})
    )
    return path


class TokenEndpoint:
    def __init__(self):
        self.calls = []
        self.refresh_status = 200

    def __call__(self, req: httpx.Request) -> httpx.Response:
        form = parse_qs(req.content.decode())
        self.calls.append((str(req.url), form))
        if str(req.url).endswith("/revoke"):
            return httpx.Response(200)
        if form["grant_type"] == ["authorization_code"]:
            return httpx.Response(
                200,
                json={
                    "access_token": "at-1",
                    "refresh_token": "rt-1",
                    "expires_in": 3600,
                    "scope": f"{SCOPE_READONLY} {SCOPE_WRITE}",
                },
            )
        if self.refresh_status != 200:
            return httpx.Response(self.refresh_status, json={"error": "invalid_grant"})
        return httpx.Response(200, json={"access_token": "at-2", "expires_in": 3600})


def make(tmp_path, secrets_file, clock=lambda: 1000.0):
    endpoint = TokenEndpoint()
    s = Settings(mode="live", data_dir=tmp_path / "data", client_secrets_file=secrets_file)
    auth = GoogleOAuth(s, http=httpx.Client(transport=httpx.MockTransport(endpoint)), clock=clock)
    return auth, endpoint


def test_pkce_challenge_is_s256_of_verifier():
    verifier, challenge = pkce_pair()
    expected = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    )
    assert challenge == expected and 43 <= len(verifier) <= 128


def test_start_requests_minimum_scopes_with_pkce(tmp_path, secrets_file):
    auth, _ = make(tmp_path, secrets_file)
    out = auth.start("read")
    try:
        q = parse_qs(urlparse(out["authorization_url"]).query)
        assert q["scope"] == [SCOPE_READONLY]  # read-only unless write requested (NFR-5)
        assert q["code_challenge_method"] == ["S256"]
        assert q["redirect_uri"][0].startswith("http://127.0.0.1:")
        assert "client_secret" not in out["authorization_url"]
        out_rw = auth.start("read_write")
        q2 = parse_qs(urlparse(out_rw["authorization_url"]).query)
        assert set(q2["scope"][0].split()) == {SCOPE_READONLY, SCOPE_WRITE}
    finally:
        auth._pending["done"] = True


def test_code_exchange_stores_protected_token(tmp_path, secrets_file):
    auth, endpoint = make(tmp_path, secrets_file)
    auth.start("read_write")
    state = auth._pending["state"]
    auth.complete_authorization("auth-code", state)
    form = endpoint.calls[-1][1]
    assert form["code_verifier"] == [auth._pending["verifier"]]
    assert auth.store.path.exists()
    if os.name == "posix":
        assert stat.S_IMODE(auth.store.path.stat().st_mode) == 0o600
    st = auth.status()
    assert st["authorized"] and st["can_create_playlists"]
    assert "at-1" not in json.dumps(st) and "rt-1" not in json.dumps(st)  # never exposed
    assert auth.access_token(write=True) == "at-1"


def test_state_mismatch_rejected(tmp_path, secrets_file):
    auth, _ = make(tmp_path, secrets_file)
    auth.start("read")
    auth._pending["done"] = True
    with pytest.raises(YtMcpError) as exc:
        auth.complete_authorization("code", "wrong-state")
    assert exc.value.code == "AUTH_FAILED"
    assert not auth.store.path.exists()


def test_scope_checks(tmp_path, secrets_file):
    auth, _ = make(tmp_path, secrets_file)
    with pytest.raises(YtMcpError) as exc:
        auth.require(write=False)
    assert exc.value.code == "AUTH_REQUIRED"
    auth.store.save(
        {
            "access_token": "a",
            "refresh_token": "r",
            "expires_at": 10**10,
            "scopes": [SCOPE_READONLY],
        }
    )
    auth.require(write=False)
    with pytest.raises(YtMcpError) as exc:
        auth.require(write=True)
    assert exc.value.code == "INSUFFICIENT_SCOPE"


def test_refresh_when_expired(tmp_path, secrets_file):
    auth, _ = make(tmp_path, secrets_file, clock=lambda: 5000.0)
    auth.store.save(
        {
            "access_token": "old",
            "refresh_token": "r",
            "expires_at": 4000,
            "scopes": [SCOPE_READONLY],
        }
    )
    assert auth.access_token() == "at-2"
    assert auth.store.load()["refresh_token"] == "r"  # kept when Google omits it


def test_refresh_invalid_grant_deletes_token_7_day_expiry(tmp_path, secrets_file):
    auth, endpoint = make(tmp_path, secrets_file, clock=lambda: 5000.0)
    endpoint.refresh_status = 400
    auth.store.save(
        {
            "access_token": "old",
            "refresh_token": "r",
            "expires_at": 4000,
            "scopes": [SCOPE_READONLY],
        }
    )
    with pytest.raises(YtMcpError) as exc:
        auth.access_token()
    assert exc.value.code == "AUTH_EXPIRED"
    assert "7 days" in exc.value.next_action and "auth_start" in exc.value.next_action
    assert not auth.store.path.exists()  # NFR-7: revoked/expired tokens deleted


def test_revoke_deletes_local_tokens(tmp_path, secrets_file):
    auth, endpoint = make(tmp_path, secrets_file)
    auth.store.save({"access_token": "a", "refresh_token": "r", "expires_at": 10**10, "scopes": []})
    out = auth.revoke()
    assert out["local_tokens_deleted"] and out["revoked_at_google"]
    assert not auth.store.path.exists()


def test_missing_client_secrets_is_config_error(tmp_path):
    auth = GoogleOAuth(Settings(mode="live", data_dir=tmp_path))
    with pytest.raises(YtMcpError) as exc:
        auth.start("read")
    assert exc.value.code == "CONFIG_ERROR"


@pytest.mark.skipif(os.name != "nt", reason="Windows DPAPI and DACL")
def test_windows_legacy_token_is_migrated_and_protected(tmp_path):
    from yt_mcp.auth.tokens import TokenStore

    store = TokenStore(tmp_path / "token.json")
    sample = {"access_token": "local-test-placeholder", "scopes": []}
    store.path.write_text(json.dumps(sample), encoding="utf-8")
    assert store.load() == sample
    assert store.permissions_ok()
    assert "local-test-placeholder" not in store.path.read_text(encoding="utf-8")
    assert store.load() == sample
    assert store.delete()
    assert store.load() is None
