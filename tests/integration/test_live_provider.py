"""TQ-2 / TQ-4 / NFR-1: LiveProvider against a mocked HTTP transport (no real network).

Covers request shape, API-key vs OAuth usage, batching, 10 s timeout, at most 2 retries,
error mapping (quotaExceeded, rate limits, youtubeSignupRequired, expired tokens) and
per-request quota metering.
"""

import json

import httpx
import pytest

from tests.conftest import FIXTURES
from yt_mcp.auth.replay import ReplayAuth
from yt_mcp.config import Settings
from yt_mcp.context import LedgerMeter
from yt_mcp.errors import YtMcpError
from yt_mcp.provider.live import BASE_URL, LiveProvider
from yt_mcp.quota import QuotaLedger
from yt_mcp.storage import Storage

VIDEOS = {v["id"]: v for v in FIXTURES["videos"]["items"]}


def err_body(reason, status=403):
    return {"error": {"code": status, "message": reason, "errors": [{"reason": reason}]}}


class Recorder:
    def __init__(self, responder):
        self.responder = responder
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.responder(request, len(self.requests))


def make(tmp_path, responder, *, api_key="test-key-not-real", auth=None):
    s = Settings(mode="live", data_dir=tmp_path, api_key=api_key)
    store = Storage(tmp_path / "db.sqlite3")
    ledger = QuotaLedger(store, s)
    rec = Recorder(responder)
    client = httpx.Client(base_url=BASE_URL, transport=httpx.MockTransport(rec), timeout=10.0)
    sleeps = []
    prov = LiveProvider(
        s, auth or ReplayAuth("granted"), LedgerMeter(ledger), http=client, sleep=sleeps.append
    )
    return prov, rec, ledger, sleeps


def test_get_videos_batches_and_uses_api_key(tmp_path):
    def responder(req, n):
        ids = req.url.params["id"].split(",")
        return httpx.Response(200, json={"items": [VIDEOS[i] for i in ids if i in VIDEOS]})

    prov, rec, ledger, _ = make(tmp_path, responder)
    ids = list(VIDEOS)[:30] + [f"zz{n:09d}" for n in range(40)]  # 70 ids -> 2 batches
    videos = prov.get_videos(ids)
    assert len(rec.requests) == 2
    assert all(r.url.params["key"] == "test-key-not-real" for r in rec.requests)
    assert "Authorization" not in rec.requests[0].headers
    assert rec.requests[0].url.params["part"] == "snippet,contentDetails,statistics,status"
    assert len(videos) == 30 and videos[0].duration_seconds
    assert ledger.used()["units"] == 2  # metered per request


def test_personal_calls_use_bearer_token_not_key(tmp_path):
    prov, rec, _, _ = make(tmp_path, lambda req, n: httpx.Response(200, json={"items": []}))
    prov.get_subscriptions(10)
    req = rec.requests[0]
    assert req.headers["Authorization"].startswith("Bearer ")
    assert "key" not in req.url.params
    assert req.url.params["mine"] == "true"


def test_timeout_configured_to_10_seconds(tmp_path):
    s = Settings(mode="live", data_dir=tmp_path)
    prov = LiveProvider(s, ReplayAuth("granted"))
    assert prov.http.timeout.read == 10.0


def test_transient_timeout_retried_at_most_twice(tmp_path):
    def responder(req, n):
        raise httpx.ReadTimeout("slow", request=req)

    prov, rec, ledger, sleeps = make(tmp_path, responder)
    with pytest.raises(YtMcpError) as exc:
        prov.get_videos(["pyBasics001"])
    assert exc.value.code == "NETWORK_ERROR"
    assert len(rec.requests) == 3  # 1 attempt + 2 retries (NFR-1)
    assert len(sleeps) == 2


def test_rate_limit_retried_then_succeeds(tmp_path):
    def responder(req, n):
        if n == 1:
            return httpx.Response(429, json=err_body("rateLimitExceeded", 429))
        return httpx.Response(200, json={"items": [VIDEOS["pyBasics001"]]})

    prov, rec, _, _ = make(tmp_path, responder)
    assert prov.get_videos(["pyBasics001"])[0].id == "pyBasics001"
    assert len(rec.requests) == 2


def test_rate_limit_exhausts_retries(tmp_path):
    prov, rec, _, _ = make(
        tmp_path, lambda r, n: httpx.Response(403, json=err_body("userRateLimitExceeded"))
    )
    with pytest.raises(YtMcpError) as exc:
        prov.get_videos(["pyBasics001"])
    assert exc.value.code == "RATE_LIMITED" and len(rec.requests) == 3


def test_quota_exceeded_not_retried_and_marks_ledger(tmp_path):
    prov, rec, ledger, _ = make(
        tmp_path, lambda r, n: httpx.Response(403, json=err_body("quotaExceeded"))
    )
    with pytest.raises(YtMcpError) as exc:
        prov.search_videos("python", 10)
    assert exc.value.code == "QUOTA_EXCEEDED"
    assert len(rec.requests) == 1
    assert ledger.is_exhausted()


def test_youtube_signup_required_maps_to_no_channel(tmp_path):
    prov, _, _, _ = make(
        tmp_path, lambda r, n: httpx.Response(403, json=err_body("youtubeSignupRequired"))
    )
    with pytest.raises(YtMcpError) as exc:
        prov.insert_playlist("t", "d", "private")
    assert exc.value.code == "NO_CHANNEL"
    assert "create_channel" in exc.value.next_action


def test_expired_token_refreshes_once_then_retries(tmp_path):
    class Auth(ReplayAuth):
        refreshed = 0

        def refresh(self):
            Auth.refreshed += 1
            return {}

    def responder(req, n):
        if n == 1:
            return httpx.Response(401, json=err_body("authError", 401))
        return httpx.Response(200, json={"items": []})

    prov, rec, _, _ = make(tmp_path, responder, auth=Auth("granted"))
    prov.get_my_playlists(5)
    assert Auth.refreshed == 1 and len(rec.requests) == 2


def test_expired_token_refresh_rejected(tmp_path):
    prov, _, _, _ = make(
        tmp_path,
        lambda r, n: httpx.Response(401, json=err_body("authError", 401)),
        auth=ReplayAuth("expired"),
    )
    with pytest.raises(YtMcpError) as exc:
        prov.get_liked_videos(5)
    assert exc.value.code == "AUTH_EXPIRED"


def test_not_found_and_server_error_mapping(tmp_path):
    prov, _, _, _ = make(
        tmp_path, lambda r, n: httpx.Response(404, json=err_body("playlistNotFound", 404))
    )
    with pytest.raises(YtMcpError) as exc:
        prov.get_playlist_items("PLx", 10)
    assert exc.value.code == "NOT_FOUND"
    prov, rec, _, _ = make(tmp_path, lambda r, n: httpx.Response(503, text="unavailable"))
    with pytest.raises(YtMcpError) as exc:
        prov.get_videos(["pyBasics001"])
    assert exc.value.code == "API_UNAVAILABLE" and len(rec.requests) == 3


def test_insert_playlist_request_body_private(tmp_path):
    def responder(req, n):
        body = json.loads(req.content)
        assert body["status"]["privacyStatus"] == "private"
        assert req.headers["Authorization"].startswith("Bearer ")
        return httpx.Response(200, json={"id": "PLnew"})

    prov, _, ledger, _ = make(tmp_path, responder)
    assert prov.insert_playlist("Title", "Desc", "private") == "PLnew"
    assert ledger.used()["units"] == 50


def test_search_paging_and_channel_resolution(tmp_path):
    def responder(req, n):
        if req.url.path.endswith("/search"):
            if "pageToken" not in req.url.params:
                return httpx.Response(
                    200,
                    json={
                        "items": [{"id": {"videoId": f"v{i:010d}"}} for i in range(50)],
                        "nextPageToken": "p2",
                    },
                )
            return httpx.Response(
                200, json={"items": [{"id": {"videoId": f"w{i:010d}"}} for i in range(50)]}
            )
        assert req.url.params["forHandle"] == "@mlmentor"
        return httpx.Response(200, json={"items": [{"id": "UC" + "m" * 22}]})

    prov, rec, ledger, _ = make(tmp_path, responder)
    assert len(prov.search_videos("python", 80)) == 80
    assert ledger.used()["search"] == 2
    from yt_mcp.validation import parse_channel_ref

    assert prov.resolve_channel(parse_channel_ref("@mlmentor")) == "UC" + "m" * 22


def test_uncertain_playlist_post_does_not_retry_and_is_metered(tmp_path):
    def responder(req, n):
        raise httpx.ReadTimeout("result lost", request=req)

    prov, rec, ledger, sleeps = make(tmp_path, responder)
    with pytest.raises(YtMcpError) as exc:
        prov.insert_playlist("Title", "Desc", "private")
    assert exc.value.code == "WRITE_OUTCOME_UNKNOWN"
    assert len(rec.requests) == 1 and not sleeps
    assert ledger.used()["units"] == 50


def test_the_overall_attempt_deadline_bounds_a_slow_transport(tmp_path):
    from threading import Event

    release = Event()

    def responder(req, n):
        release.wait(3)
        return httpx.Response(200, json={"items": []})

    prov, rec, ledger, _ = make(tmp_path, responder)
    prov.settings.http_timeout_seconds = 0.05
    prov.settings.http_max_retries = 0
    try:
        with pytest.raises(YtMcpError) as exc:
            prov.get_videos(["pyBasics001"])
        assert exc.value.code == "NETWORK_ERROR"
        assert exc.value.details["kind"] == "timeout"
        assert len(rec.requests) == ledger.used()["units"] == 1
    finally:
        release.set()


def test_public_oauth_fallback_excludes_private_video_metadata(tmp_path):
    private = {**VIDEOS["pyBasics001"], "status": {"privacyStatus": "private"}}
    provider, recorder, _, _ = make(
        tmp_path,
        lambda request, attempt: httpx.Response(200, json={"items": [private]}),
        api_key=None,
    )
    assert provider.get_videos(["pyBasics001"]) == []
    personal = provider.get_videos(["pyBasics001"], personal=True)
    assert personal[0].privacy_status == "private"
    assert all(
        request.headers["Authorization"].startswith("Bearer ") for request in recorder.requests
    )
