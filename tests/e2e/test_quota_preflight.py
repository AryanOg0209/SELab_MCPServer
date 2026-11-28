"""TQ-6 / FR-7.2 / FR-5.5: over-budget workflows are rejected BEFORE any API call."""

import pytest

from tests.conftest import call_tool

WORKFLOWS = [
    ("get_video_details", {"video": "pyBasics001"}),
    ("find_similar_videos", {"video": "pyBasics001"}),
    ("find_similar_channels", {"channel": "@mlmentor"}),
    ("recommend_videos", {}),
    ("analyze_engagement", {}),
    ("propose_playlist", {"topic": "python", "total_minutes": 60}),
]


@pytest.mark.parametrize("tool,args", WORKFLOWS)
def test_unit_budget_exhausted_rejects_before_any_call(make_ctx, tool, args):
    ctx = make_ctx(daily_unit_limit=200, quota_reserve_units=200)  # 0 units available
    out = call_tool(ctx, tool, args)
    assert out["error"]["code"] == "QUOTA_BUDGET_EXCEEDED"
    assert ctx.raw_provider.calls == []  # provider never called
    assert ctx.ledger.used() == {"units": 0, "search": 0}
    assert out["error"]["details"]["estimated_cost"]


@pytest.mark.parametrize(
    "tool,args", [w for w in WORKFLOWS if w[0] not in ("get_video_details", "analyze_engagement")]
)
def test_search_bucket_exhausted_rejects_before_any_call(make_ctx, tool, args):
    ctx = make_ctx(daily_search_limit=0)
    out = call_tool(ctx, tool, args)
    assert out["error"]["code"] == "QUOTA_BUDGET_EXCEEDED"
    assert ctx.raw_provider.calls == []


def test_create_rejected_before_first_write_when_quota_insufficient(make_ctx):
    # Enough for the proposal (search + videos.list), not for 50 + 50*n write units.
    ctx = make_ctx(daily_unit_limit=100, quota_reserve_units=0)
    prop = call_tool(
        ctx,
        "propose_playlist",
        {"topic": "python beginners", "total_minutes": 60, "max_video_minutes": 20},
    )
    assert prop["ok"] and prop["video_count"] >= 4
    before = list(ctx.raw_provider.calls)
    out = call_tool(
        ctx,
        "create_playlist",
        {
            "proposal_id": prop["proposal_id"],
            "proposal_hash": prop["proposal_hash"],
            "confirmed": True,
        },
    )
    assert out["error"]["code"] == "QUOTA_BUDGET_EXCEEDED"
    new_calls = ctx.raw_provider.calls[len(before) :]
    assert "insert_playlist" not in new_calls and "insert_playlist_item" not in new_calls
    assert new_calls == []
    assert ctx.raw_provider.created == {}


def test_estimate_matches_actual_usage_upper_bound(make_ctx):
    ctx = make_ctx()
    out = call_tool(ctx, "find_similar_videos", {"video": "pyBasics001"})
    used = ctx.ledger.used()
    assert used["units"] <= out["quota_estimate"]["units"]
    assert used["search"] <= out["quota_estimate"]["search"]


def test_cached_discovery_still_works_after_quota_exhaustion(make_ctx, fixtures_copy):
    fixtures_copy["videos"]["search_only"] = []
    ctx = make_ctx(fixtures=fixtures_copy)
    args = {"video": "pyBasics001"}
    assert call_tool(ctx, "find_similar_videos", args)["ok"]
    calls = list(ctx.raw_provider.calls)
    ctx.ledger.mark_exhausted()
    assert call_tool(ctx, "get_video_details", args)["ok"]
    assert call_tool(ctx, "find_similar_videos", args)["ok"]
    assert ctx.raw_provider.calls == calls


def test_warm_source_is_credited_before_search_and_metadata_dispatch(make_ctx, monkeypatch):
    ctx = make_ctx(daily_unit_limit=2, quota_reserve_units=0, daily_search_limit=1)
    args = {"video": "pyBasics001"}
    assert call_tool(ctx, "get_video_details", args)["ok"]
    require = ctx.ledger.require

    def expire_after_preflight(*args, **kwargs):
        result = require(*args, **kwargs)
        ctx.storage.execute(
            "DELETE FROM cache_entries WHERE cache_key = ?", ("replay:video:pyBasics001",)
        )
        return result

    monkeypatch.setattr(ctx.ledger, "require", expire_after_preflight)
    result = call_tool(ctx, "find_similar_videos", {**args, "candidate_pool": 5})
    assert result["ok"]
    assert result["quota_estimate"] == {"units": 1, "search": 1}
    assert ctx.ledger.used() == {"units": 2, "search": 1}
    assert ctx.raw_provider.calls == ["get_videos", "search_videos", "get_videos"]


def test_cached_proposal_search_can_run_with_no_search_budget(make_ctx):
    ctx = make_ctx(daily_search_limit=1)
    args = {"topic": "python beginners", "total_minutes": 60}
    first = call_tool(ctx, "propose_playlist", args)
    assert first["ok"] and ctx.ledger.remaining()["search"] == 0
    second = call_tool(ctx, "propose_playlist", args)
    assert second["ok"]
    assert second["videos"] == first["videos"]
    assert second["quota_estimate"]["search"] == 0
    assert ctx.raw_provider.calls.count("search_videos") == 1
