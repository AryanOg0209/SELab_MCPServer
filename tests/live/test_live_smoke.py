"""TQ-5: scheduled live tests against the real YouTube Data API with a FIXED quota budget.

Excluded from normal runs (``-m 'not live'`` in pyproject). Run by
.github/workflows/live-tests.yml on a schedule, or locally:

    YT_MCP_API_KEY=... pytest -m live tests/live

Budget: at most YT_MCP_LIVE_BUDGET_UNITS units (default 20) and
YT_MCP_LIVE_BUDGET_SEARCH search calls (default 2). The quota ledger enforces it: a test
that would exceed the budget is rejected before calling the API.
"""

import os

import pytest

from tests.conftest import call_tool
from yt_mcp.config import Settings
from yt_mcp.context import build_context

pytestmark = pytest.mark.live

API_KEY = os.environ.get("YT_MCP_API_KEY")
BUDGET_UNITS = int(os.environ.get("YT_MCP_LIVE_BUDGET_UNITS", "20"))
BUDGET_SEARCH = int(os.environ.get("YT_MCP_LIVE_BUDGET_SEARCH", "2"))
STABLE_VIDEO = "jNQXAC9IVRw"  # "Me at the zoo" - a long-lived public video


@pytest.fixture(scope="module")
def live_ctx(tmp_path_factory):
    if not API_KEY:
        pytest.skip("YT_MCP_API_KEY not set")
    s = Settings(
        mode="live",
        data_dir=tmp_path_factory.mktemp("live"),
        api_key=API_KEY,
        daily_unit_limit=BUDGET_UNITS,
        daily_search_limit=BUDGET_SEARCH,
        quota_reserve_units=0,
    )
    return build_context(s)


def test_live_get_video_details(live_ctx):
    out = call_tool(live_ctx, "get_video_details", {"video": STABLE_VIDEO})
    assert out["ok"], out
    assert out["duration_seconds"] and out["title"]


def test_live_find_similar_videos_small_pool(live_ctx):
    out = call_tool(
        live_ctx,
        "find_similar_videos",
        {"video": STABLE_VIDEO, "candidate_pool": 5, "max_results": 3},
    )
    assert out["ok"], out
    assert STABLE_VIDEO not in [r["video_id"] for r in out["results"]]


def test_live_budget_respected(live_ctx):
    used = live_ctx.ledger.used()
    assert used["units"] <= BUDGET_UNITS and used["search"] <= BUDGET_SEARCH
