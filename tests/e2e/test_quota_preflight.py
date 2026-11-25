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
