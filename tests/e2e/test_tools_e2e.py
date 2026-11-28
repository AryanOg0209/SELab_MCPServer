"""TQ-3: end-to-end tests of FR-1..FR-5 through the MCP interface (in-process client)."""

import asyncio

from mcp import Client

from tests.conftest import call_tool
from yt_mcp.server import create_server

EXPECTED_TOOLS = {
    "get_video_details",
    "find_similar_videos",
    "find_similar_channels",
    "recommend_videos",
    "analyze_engagement",
    "propose_playlist",
    "create_playlist",
    "auth_start",
    "get_server_status",
}


def test_server_exposes_nine_tools_and_skill_resources(make_ctx):
    server = create_server(make_ctx())

    async def run():
        async with Client(server) as c:
            tools = (await c.list_tools()).tools
            resources = (await c.list_resources()).resources
            text = (await c.read_resource("skill://video-to-playlist")).contents[0].text
            text2 = (await c.read_resource("skill://local-check")).contents[0].text
            return tools, resources, text, text2

    tools, resources, text, text2 = asyncio.run(run())
    assert {t.name for t in tools} == EXPECTED_TOOLS
    assert all(t.description for t in tools)
    create = next(t for t in tools if t.name == "create_playlist")
    assert create.input_schema["properties"]["confirmed"]["type"] == "boolean"
    assert {str(r.uri) for r in resources} == {"skill://video-to-playlist", "skill://local-check"}
    assert "name: video-to-playlist" in text and "name: local-check" in text2


def test_get_video_details_metadata_only(make_ctx):
    out = call_tool(
        make_ctx(), "get_video_details", {"video": "https://www.youtube.com/watch?v=pyBasics001"}
    )
    assert out["ok"] and out["video_id"] == "pyBasics001"
    assert out["duration_seconds"] == 1100 and out["category"] == "Education"
    assert "No transcript" in out["summary_basis"]


def test_fr1_similar_videos(make_ctx):
    out = call_tool(make_ctx(), "find_similar_videos", {"video": "pyDecorat01", "max_results": 5})
    assert out["ok"] and 0 < out["result_count"] <= 5
    ids = [r["video_id"] for r in out["results"]]
    assert "pyDecorat01" not in ids  # source excluded
    assert "pyDeleted01" not in ids and "pyPrivate01" not in ids  # unavailable excluded
    assert len(ids) == len(set(ids))  # no duplicates
    assert out["excluded"]["source_video"] == 1
    sims = [r["similarity"] for r in out["results"]]
    assert sims == sorted(sims, reverse=True)
    assert all(r["why_similar"] for r in out["results"])
    assert "not a YouTube metric" in out["score_label"]
    assert all(r["video_id"].startswith(("py", "ml", "ds")) for r in out["results"])


def test_fr1_source_without_tags(make_ctx):
    out = call_tool(make_ctx(), "find_similar_videos", {"video": "pyNoTags001"})
    assert out["ok"] and out["result_count"] > 0


def test_fr2_similar_channels(make_ctx):
    out = call_tool(
        make_ctx(), "find_similar_channels", {"channel": "https://www.youtube.com/@pythontutorhub"}
    )
    assert out["ok"]
    titles = [r["title"] for r in out["results"]]
    assert "Python Tutor Hub" not in titles
    assert titles and titles[0] in ("CodeCraft Academy", "Data Dojo")
    assert all(r["why_similar"] for r in out["results"])


def test_fr2_hidden_statistics_source(make_ctx):
    out = call_tool(make_ctx(), "find_similar_channels", {"channel": "@mlmentor"})
    assert out["ok"] and out["source"]["statistics_hidden"] is True
    assert any("hides its subscriber count" in n for n in out["notes"])


def test_fr3_recommendations(make_ctx):
    out = call_tool(make_ctx(), "recommend_videos", {"max_results": 5})
    assert out["ok"] and out["status"] == "ok" and out["recommendations"]
    liked = {
        "pyDecorat01",
        "pyAsyncio01",
        "mlLinReg001",
        "mlNeural001",
        "ckSourdo001",
        "gtChords001",
        "pyTesting01",
        "dsPandas001",
    }
    assert not liked & {r["video_id"] for r in out["recommendations"]}
    assert all(r["why_recommended"] for r in out["recommendations"])
    assert "not provide watch history" in out["notice"]
    assert set(out["signal_sources"]) >= {"liked_videos", "subscriptions", "playlists"}


def test_fr4_analysis(make_ctx):
    out = call_tool(make_ctx(), "analyze_engagement", {"period_days": 90})
    assert out["ok"] and out["status"] == "ok"
    assert out["top_channels"]["items"] and out["top_categories"]["items"]
    assert out["duration_preferences"]["median_minutes"] > 0
    assert "app-computed" in out["top_channels"]["source"]
    assert out["subscriptions"]["source"] == "reported by YouTube"
    assert out["trends"]["subscriptions_by_month"] and out["trends"]["playlist_additions_by_month"]
    assert "watch history" in out["notice"]
    text = str(out).lower()
    assert "watch time:" not in text and "you watched" not in text


def test_fr5_propose_then_confirmed_create(make_ctx):
    ctx = make_ctx()
    prop = call_tool(
        ctx,
        "propose_playlist",
        {"topic": "python beginners", "total_minutes": 60, "max_video_minutes": 20},
    )
    assert prop["ok"] and prop["nothing_written"] and prop["privacy"] == "private"
    assert prop["total_minutes"] <= 60
    assert all(v["duration_minutes"] <= 20 for v in prop["videos"])
    for key in (
        "videos",
        "total_duration",
        "language_coverage",
        "privacy",
        "unmet_constraints",
        "expires_at",
    ):
        assert key in prop
    assert ctx.raw_provider.created == {}  # NFR-3: proposal never writes

    out = call_tool(
        ctx,
        "create_playlist",
        {
            "proposal_id": prop["proposal_id"],
            "proposal_hash": prop["proposal_hash"],
            "confirmed": True,
        },
    )
    assert out["ok"] and out["status"] == "created"
    created = ctx.raw_provider.created[out["playlist_id"]]
    assert created["privacy"] == "private"
    assert created["items"] == [v["video_id"] for v in prop["videos"]]
    assert out["added_count"] == prop["video_count"]


def test_fr5_language_constraint_and_shortfall(make_ctx):
    prop = call_tool(
        make_ctx(), "propose_playlist", {"topic": "python", "total_minutes": 120, "language": "hi"}
    )
    assert prop["ok"]
    assert {v["language"] for v in prop["videos"]} == {"hi"}
    assert prop["language_coverage"]["matching"] == prop["video_count"]
    assert prop["unmet_constraints"] and "shortfall" in prop["unmet_constraints"][0]
    assert prop["excluded_candidates"]["different_language"] > 0


def test_server_status_reports_mode_quota_and_no_secrets(make_ctx):
    ctx = make_ctx(api_key="AIzaFAKEKEYFORTESTS000000000000000000")
    out = call_tool(ctx, "get_server_status")
    assert out["ok"] and out["provider_mode"] == "replay" and out["network_used"] is False
    assert out["credentials"]["api_key_configured"] is True
    assert "AIza" not in str(out)
    assert out["quota"]["units"]["daily_limit"] == 10_000
    assert out["quota"]["search_calls"]["daily_limit"] == 100


def test_auth_start_and_revoke_replay(make_ctx):
    ctx = make_ctx(auth_state="none")
    assert call_tool(ctx, "recommend_videos")["error"]["code"] == "AUTH_REQUIRED"
    out = call_tool(ctx, "auth_start", {"scopes": "read"})
    assert out["ok"] and out["simulated"]
    assert call_tool(ctx, "recommend_videos")["ok"]
    call_tool(ctx, "auth_start", {"revoke": True})
    assert call_tool(ctx, "analyze_engagement")["error"]["code"] == "AUTH_REQUIRED"


def test_fr5_minimum_video_length_excludes_shorts(make_ctx):
    out = call_tool(make_ctx(), "propose_playlist", {"topic": "python", "total_minutes": 120})
    assert "pyShort0001" not in [v["video_id"] for v in out["videos"]]  # 45 s clip
    assert out["excluded_candidates"]["shorter_than_60_s"] >= 1
    assert all(v["duration_minutes"] >= 1 for v in out["videos"])
    out = call_tool(
        make_ctx(min_video_seconds=0), "propose_playlist", {"topic": "python", "total_minutes": 120}
    )
    assert "shorter_than_0_s" not in out["excluded_candidates"]


def test_all_mcp_tools_publish_object_output_schemas(make_ctx):
    import asyncio

    from jsonschema import Draft202012Validator
    from mcp import Client

    from yt_mcp.server import create_server

    async def check():
        async with Client(create_server(make_ctx())) as client:
            tools = (await client.list_tools()).tools
            assert len(tools) == 9
            for tool in tools:
                schema = tool.output_schema
                assert schema is not None and schema["type"] == "object", tool.name
                Draft202012Validator.check_schema(schema)
                Draft202012Validator(schema).validate(
                    {
                        "ok": False,
                        "error": {
                            "code": "EXAMPLE",
                            "message": "Example failure",
                            "next_action": "Try again",
                        },
                    }
                )
            tool = next(tool for tool in tools if tool.name == "get_video_details")
            result = await client.call_tool(tool.name, {"video": "pyBasics001"})
            assert not result.is_error
            Draft202012Validator(tool.output_schema).validate(result.structured_content)

    asyncio.run(check())
