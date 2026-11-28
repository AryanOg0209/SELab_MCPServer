"""FR-5.4 - FR-5.6, NFR-3, NFR-4: confirmation gate, expiry, idempotency, partial failure."""

import json

from tests.conftest import Clock, call_tool
from yt_mcp.errors import YtMcpError
from yt_mcp.services import playlist as svc


def propose(ctx, **kw):
    args = {"topic": "python beginners", "total_minutes": 60, "max_video_minutes": 20, **kw}
    out = call_tool(ctx, "propose_playlist", args)
    assert out["ok"], out
    return out


def create(ctx, prop, confirmed=True, phash=None):
    return call_tool(
        ctx,
        "create_playlist",
        {
            "proposal_id": prop["proposal_id"],
            "proposal_hash": phash or prop["proposal_hash"],
            "confirmed": confirmed,
        },
    )


def test_requires_explicit_confirmation(make_ctx):
    ctx = make_ctx()
    prop = propose(ctx)
    for value in (False,):
        out = create(ctx, prop, confirmed=value)
        assert out["error"]["code"] == "CONFIRMATION_REQUIRED"
    out = call_tool(
        ctx,
        "create_playlist",
        {"proposal_id": prop["proposal_id"], "proposal_hash": prop["proposal_hash"]},
    )
    assert out["error"]["code"] == "CONFIRMATION_REQUIRED"  # default is False
    for value in ("true", "yes", 1, "confirmed=true"):
        out = create(ctx, prop, confirmed=value)
        assert not out["ok"]  # strict boolean: strings/ints rejected by schema
    assert ctx.raw_provider.created == {}
    assert "insert_playlist" not in ctx.raw_provider.calls


def test_service_gate_requires_literal_true(make_ctx):
    ctx = make_ctx()
    prop = propose(ctx)
    for value in (1, "true", "yes", None):
        try:
            svc.create_playlist(ctx, prop["proposal_id"], prop["proposal_hash"], value)
            raise AssertionError("gate bypassed")
        except YtMcpError as err:
            assert err.code == "CONFIRMATION_REQUIRED"


def test_absent_proposal_rejected(make_ctx):
    ctx = make_ctx()
    out = call_tool(
        ctx,
        "create_playlist",
        {"proposal_id": "0" * 32, "proposal_hash": "0" * 64, "confirmed": True},
    )
    assert out["error"]["code"] == "PROPOSAL_NOT_FOUND"


def test_changed_proposal_rejected(make_ctx):
    ctx = make_ctx()
    prop = propose(ctx)
    out = create(ctx, prop, phash="f" * 64)
    assert out["error"]["code"] == "PROPOSAL_CHANGED"
    # tampering with the stored content is also detected
    row = ctx.storage.query(
        "SELECT content_json FROM proposals WHERE proposal_id=?", (prop["proposal_id"],)
    )[0]
    content = json.loads(row["content_json"])
    content["privacy"] = "public"
    ctx.storage.execute(
        "UPDATE proposals SET content_json=? WHERE proposal_id=?",
        (json.dumps(content), prop["proposal_id"]),
    )
    assert create(ctx, prop)["error"]["code"] == "PROPOSAL_CHANGED"
    assert ctx.raw_provider.created == {}


def test_expired_proposal_rejected(make_ctx):
    clock = Clock()
    ctx = make_ctx(clock=clock, proposal_ttl_seconds=600)
    prop = propose(ctx)
    clock.advance(601)
    out = create(ctx, prop)
    assert out["error"]["code"] == "PROPOSAL_EXPIRED"
    assert create(ctx, prop)["error"]["code"] == "PROPOSAL_EXPIRED"
    assert ctx.raw_provider.created == {}


def test_retry_never_creates_duplicate(make_ctx):
    ctx = make_ctx()
    prop = propose(ctx)
    first = create(ctx, prop)
    second = create(ctx, prop)
    assert first["status"] == second["status"] == "created"
    assert second["already_created"] is True
    assert second["playlist_id"] == first["playlist_id"]
    assert len(ctx.raw_provider.created) == 1
    assert ctx.raw_provider.calls.count("insert_playlist") == 1


def test_partial_failure_reported_and_resumed_in_same_playlist(make_ctx):
    ctx = make_ctx()
    prop = propose(ctx)
    victim = prop["videos"][1]["video_id"]
    ctx.raw_provider.fail_insert_video_ids = {victim}
    out = create(ctx, prop)
    assert out["ok"] and out["status"] == "partially_created"
    assert [f["video_id"] for f in out["failed_or_skipped"]] == [victim]
    assert out["failed_or_skipped"][0]["error_code"] == "NOT_FOUND"
    assert "SAME playlist" in out["next_action"]
    pid = out["playlist_id"]

    ctx.raw_provider.fail_insert_video_ids = set()
    retry = create(ctx, prop)
    assert retry["status"] == "created" and retry["playlist_id"] == pid
    assert retry["resumed_existing_playlist"] is True
    assert len(ctx.raw_provider.created) == 1  # NFR-4: no second playlist
    items = ctx.raw_provider.created[pid]["items"]
    assert len(items) == len(set(items)) == prop["video_count"]


def test_quota_stop_marks_remaining_skipped(make_ctx):
    quota = YtMcpError("QUOTA_EXCEEDED", "q", "wait")
    ctx = make_ctx(faults={"insert_playlist_item": [None, quota]})
    prop = propose(ctx)
    out = create(ctx, prop)
    assert out["status"] == "partially_created" and out["added_count"] == 1
    states = {f["state"] for f in out["failed_or_skipped"]}
    assert states == {"failed", "skipped"} or states == {"failed"}
    assert ctx.raw_provider.calls.count("insert_playlist_item") == 2  # stopped after quota error


def test_interrupted_create_is_recovered_not_duplicated(make_ctx):
    ctx = make_ctx()
    prop = propose(ctx)
    # Simulate a crash right after playlists.insert succeeded but before the ID was saved.
    pid = ctx.raw_provider.insert_playlist(
        "x", f"desc {svc.marker(prop['proposal_id'])}", "private"
    )
    ctx.storage.execute(
        "UPDATE proposals SET status='creating', owner_channel=? WHERE proposal_id=?",
        (ctx.raw_provider.get_my_channel_id(), prop["proposal_id"]),
    )
    out = create(ctx, prop)
    assert out["status"] == "created" and out["playlist_id"] == pid
    assert len(ctx.raw_provider.created) == 1


def test_empty_proposal_cannot_be_created(make_ctx):
    ctx = make_ctx()
    prop = call_tool(
        ctx, "propose_playlist", {"topic": "quantum chromodynamics lecture", "total_minutes": 30}
    )
    assert prop["ok"] and prop["video_count"] == 0 and prop["unmet_constraints"]
    assert create(ctx, prop)["error"]["code"] == "EMPTY_PROPOSAL"


def test_privacy_shown_and_respected(make_ctx):
    ctx = make_ctx()
    prop = propose(ctx, privacy="unlisted")
    assert prop["privacy"] == "unlisted"
    out = create(ctx, prop)
    assert ctx.raw_provider.created[out["playlist_id"]]["privacy"] == "unlisted"


def test_unverified_playlist_insert_is_never_reissued(make_ctx):
    unknown = YtMcpError("WRITE_OUTCOME_UNKNOWN", "response lost")
    ctx = make_ctx(faults={"insert_playlist": [unknown]})
    prop = propose(ctx)
    assert create(ctx, prop)["error"]["code"] == "WRITE_OUTCOME_UNKNOWN"
    assert create(ctx, prop)["error"]["code"] == "PLAYLIST_RECOVERY_REQUIRED"
    assert ctx.raw_provider.calls.count("insert_playlist") == 1


def test_item_with_lost_response_is_reconciled_before_resume(make_ctx, monkeypatch):
    ctx = make_ctx()
    prop = propose(ctx)
    insert = ctx.raw_provider.insert_playlist_item

    def lost_response(playlist_id, video_id, position):
        insert(playlist_id, video_id, position)
        raise YtMcpError("WRITE_OUTCOME_UNKNOWN", "response lost")

    monkeypatch.setattr(ctx.raw_provider, "insert_playlist_item", lost_response)
    first = create(ctx, prop)
    assert first["status"] == "partially_created"
    assert first["failed_or_skipped"][0]["state"] == "in_flight"
    assert ctx.raw_provider.calls.count("insert_playlist_item") == 1

    monkeypatch.setattr(ctx.raw_provider, "insert_playlist_item", insert)
    retry = create(ctx, prop)
    assert retry["status"] == "created"
    assert retry["playlist_id"] == first["playlist_id"]
    assert ctx.raw_provider.calls.count("insert_playlist_item") == prop["video_count"]


def test_completed_result_checks_mode_authorisation_and_channel(make_ctx, monkeypatch):
    ctx = make_ctx()
    prop = propose(ctx)
    assert create(ctx, prop)["status"] == "created"
    monkeypatch.setattr(ctx.raw_provider, "get_my_channel_id", lambda: "other-channel")
    assert create(ctx, prop)["error"]["code"] == "PROPOSAL_ACCOUNT_MISMATCH"
    ctx.auth.revoke()
    assert create(ctx, prop)["error"]["code"] == "AUTH_REQUIRED"
    ctx.settings.mode = "live"
    assert create(ctx, prop)["error"]["code"] == "PROPOSAL_MODE_MISMATCH"


def test_a_second_connection_cannot_claim_an_in_flight_playlist(make_ctx, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    ctx = make_ctx()
    competing = make_ctx()
    prop = propose(ctx)
    started, finish = Event(), Event()
    original = ctx.raw_provider.insert_playlist

    def blocked_insert(*args):
        started.set()
        assert finish.wait(5)
        return original(*args)

    monkeypatch.setattr(ctx.raw_provider, "insert_playlist", blocked_insert)
    with ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(
            svc.create_playlist, ctx, prop["proposal_id"], prop["proposal_hash"], True
        )
        try:
            assert started.wait(5)
            assert create(competing, prop)["error"]["code"] == "PLAYLIST_RECOVERY_REQUIRED"
            assert "insert_playlist" not in competing.raw_provider.calls
        finally:
            finish.set()
        assert first.result()["status"] == "created"
