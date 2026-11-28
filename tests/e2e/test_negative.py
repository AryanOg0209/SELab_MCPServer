"""TQ-4: negative tests - malformed IDs, private/deleted videos, missing tags, quotaExceeded,
youtubeSignupRequired, expired tokens, rate limiting; FR-3.3 / FR-6.2 / FR-8.1."""

import pytest

from tests.conftest import call_tool
from yt_mcp.errors import YtMcpError

QUOTA = YtMcpError("QUOTA_EXCEEDED", "YouTube reports quota exhausted.", "Wait for reset.")
RATE = YtMcpError("RATE_LIMITED", "Rate limited.", "Wait.", transient=True)


@pytest.mark.parametrize("bad", ["", "abc", "https://vimeo.com/123", "watch?v=", "<script>"])
def test_malformed_video_ids(make_ctx, bad):
    for tool in ("get_video_details", "find_similar_videos"):
        out = call_tool(make_ctx(), tool, {"video": bad})
        assert out["error"]["code"] == "INVALID_VIDEO_REFERENCE"
        assert out["error"]["next_action"]


@pytest.mark.parametrize("vid", ["pyPrivate01", "pyDeleted01", "zzzzzzzzzzz"])
def test_private_or_deleted_video(make_ctx, vid):
    out = call_tool(make_ctx(), "find_similar_videos", {"video": vid})
    assert out["error"]["code"] == "VIDEO_NOT_FOUND"


def test_missing_tags_source_and_candidates(make_ctx):
    out = call_tool(make_ctx(), "find_similar_videos", {"video": "gtScales001"})
    assert out["ok"]


def test_unresolvable_channel(make_ctx):
    out = call_tool(make_ctx(), "find_similar_channels", {"channel": "@nosuchchannel"})
    assert out["error"]["code"] == "CHANNEL_NOT_FOUND"
    out = call_tool(
        make_ctx(), "find_similar_channels", {"channel": "https://www.youtube.com/c/Legacy"}
    )
    assert out["error"]["code"] == "INVALID_CHANNEL_REFERENCE"


def test_quota_exceeded_from_youtube(make_ctx):
    ctx = make_ctx(faults={"search_videos": QUOTA})
    out = call_tool(ctx, "find_similar_videos", {"video": "pyBasics001"})
    assert out["error"]["code"] == "QUOTA_EXCEEDED"
    assert ctx.ledger.is_exhausted()
    # subsequent workflows are rejected by the pre-flight check, before any call
    calls = len(ctx.raw_provider.calls)
    out = call_tool(ctx, "get_video_details", {"video": "pyBasics002"})
    assert out["error"]["code"] == "QUOTA_BUDGET_EXCEEDED"
    assert len(ctx.raw_provider.calls) == calls


def test_rate_limited(make_ctx):
    out = call_tool(
        make_ctx(faults={"get_videos": RATE}), "get_video_details", {"video": "pyBasics001"}
    )
    assert out["error"]["code"] == "RATE_LIMITED"


def test_youtube_signup_required_no_channel(make_ctx):
    ctx = make_ctx(auth_state="no_channel")
    prop = call_tool(ctx, "propose_playlist", {"topic": "python beginners", "total_minutes": 30})
    out = call_tool(
        ctx,
        "create_playlist",
        {
            "proposal_id": prop["proposal_id"],
            "proposal_hash": prop["proposal_hash"],
            "confirmed": True,
        },
    )
    assert out["error"]["code"] == "NO_CHANNEL"
    assert "create_channel" in out["error"]["next_action"]
    assert ctx.raw_provider.created == {}


def test_expired_token(make_ctx):
    ctx = make_ctx(auth_state="expired")
    for tool in ("recommend_videos", "analyze_engagement"):
        out = call_tool(ctx, tool)
        assert out["error"]["code"] == "AUTH_EXPIRED"
        assert "auth_start" in out["error"]["next_action"]


def test_not_signed_in_and_readonly_scope(make_ctx):
    assert (
        call_tool(make_ctx(auth_state="none"), "recommend_videos")["error"]["code"]
        == "AUTH_REQUIRED"
    )
    ctx = make_ctx(auth_state="readonly")
    assert call_tool(ctx, "recommend_videos")["ok"]  # read scope suffices for FR-3
    prop = call_tool(ctx, "propose_playlist", {"topic": "python beginners", "total_minutes": 30})
    out = call_tool(
        ctx,
        "create_playlist",
        {
            "proposal_id": prop["proposal_id"],
            "proposal_hash": prop["proposal_hash"],
            "confirmed": True,
        },
    )
    assert out["error"]["code"] == "INSUFFICIENT_SCOPE"
    assert "read_write" in out["error"]["next_action"]


def test_one_signal_source_inaccessible(make_ctx):
    forbidden = YtMcpError("FORBIDDEN", "Subscriptions are private.", "")
    ctx = make_ctx(faults={"get_subscriptions": forbidden})
    out = call_tool(ctx, "recommend_videos")
    assert out["ok"] and out["status"] == "ok"
    assert out["signal_sources"]["subscriptions"]["status"] == "unavailable"
    assert out["signal_sources"]["liked_videos"]["status"] == "ok"
    out = call_tool(ctx, "analyze_engagement")
    assert any("subscriptions" in m for m in out["data_availability"]["missing_or_inaccessible"])


def test_no_signals_returns_no_data(make_ctx, fixtures_copy):
    fixtures_copy["account"].update({"liked_video_ids": [], "subscriptions": [], "playlists": []})
    ctx = make_ctx(fixtures=fixtures_copy)
    for tool in ("recommend_videos", "analyze_engagement"):
        out = call_tool(ctx, tool)
        assert out["ok"] and out["status"] == "no_data"
        assert "No usable account signals" in out["message"]


def test_all_signals_fail_with_quota(make_ctx):
    ctx = make_ctx(
        faults={"get_liked_videos": QUOTA, "get_subscriptions": QUOTA, "get_my_playlists": QUOTA}
    )
    assert call_tool(ctx, "recommend_videos")["error"]["code"] == "QUOTA_EXCEEDED"


def test_invalid_playlist_constraints(make_ctx):
    ctx = make_ctx()
    cases = [
        ({"topic": "x", "total_minutes": 60}, "topic"),
        ({"topic": "python", "total_minutes": 0}, "total_minutes"),
        ({"topic": "python", "total_minutes": 601}, "total_minutes"),
        ({"topic": "python", "total_minutes": 60, "max_video_minutes": 61}, "max_video_minutes"),
        ({"topic": "python", "total_minutes": 60, "language": "english"}, "language"),
        ({"topic": "python", "total_minutes": 60, "privacy": "secret"}, "privacy"),
    ]
    for args, field in cases:
        out = call_tool(ctx, "propose_playlist", args)
        assert out["error"]["code"] == "INVALID_INPUT" and out["error"]["details"]["field"] == field
    assert ctx.raw_provider.calls == []  # validation happens before any provider call


def test_internal_errors_are_wrapped(make_ctx, monkeypatch):
    ctx = make_ctx()

    def boom(*a, **k):
        raise RuntimeError("secret internal detail ya29.abc")

    monkeypatch.setattr(ctx.provider, "get_videos", boom)
    out = call_tool(ctx, "get_video_details", {"video": "pyBasics001"})
    assert out["error"]["code"] == "INTERNAL_ERROR"
    assert "ya29" not in str(out) and "secret internal" not in str(out)


def test_malformed_video_authority_is_a_validation_error(make_ctx):
    ctx = make_ctx()
    for tool in ("get_video_details", "find_similar_videos"):
        result = call_tool(ctx, tool, {"video": "https://[youtube.com/watch?v=pyBasics001"})
        assert result["error"]["code"] == "INVALID_VIDEO_REFERENCE"
    assert ctx.raw_provider.calls == []
