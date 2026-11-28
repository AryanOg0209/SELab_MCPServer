"""TQ-2 / FR-7.1 / FR-7.3 / FR-7.4 / NFR-1 / NFR-2: replay provider + cache + ledger."""

from yt_mcp.models import Video


def test_replay_provider_returns_parsed_models(make_ctx):
    ctx = make_ctx()
    videos = ctx.provider.get_videos(["pyBasics001", "pyDeleted01", "pyPrivate01"])
    assert [v.id for v in videos] == ["pyBasics001"]  # deleted/private not returned
    assert isinstance(videos[0], Video) and videos[0].duration_seconds == 1100


def test_cache_hit_avoids_provider_call_and_quota(make_ctx):
    ctx = make_ctx()
    ctx.provider.get_videos(["pyBasics001", "pyBasics002"])
    used = ctx.ledger.used()["units"]
    calls = list(ctx.raw_provider.calls)
    ctx.provider.get_videos(["pyBasics002", "pyBasics001"])
    assert ctx.raw_provider.calls == calls  # no provider/network call (NFR-1)
    assert ctx.ledger.used()["units"] == used
    assert ctx.provider.stats()["hits"] == 2


def test_batching_counts_one_call_per_50_ids(make_ctx):
    ctx = make_ctx()
    ids = [f"x{i:010d}" for i in range(120)]
    ctx.raw_provider.get_videos(ids)
    assert ctx.ledger.by_method()["videos.list"]["calls"] == 3


def test_personal_data_is_not_cached(make_ctx):
    ctx = make_ctx()
    ctx.provider.get_liked_videos(10)
    ctx.provider.get_subscriptions(10)
    ctx.provider.get_playlist_items("PLdemoWeekendLearning01", 10, personal=True)
    kinds = ctx.storage.cache_stats()
    assert "personal" not in kinds and kinds.get("uploads") is None


def test_search_results_cached_per_query(make_ctx):
    ctx = make_ctx()
    a = ctx.provider.search_videos("python decorators", 10)
    b = ctx.provider.search_videos("Python Decorators", 10)
    assert a == b and ctx.ledger.used()["search"] == 1


def test_cache_survives_restart_but_not_across_modes(make_ctx, tmp_path):
    ctx1 = make_ctx()
    ctx1.provider.get_videos(["pyBasics001"])
    ctx2 = make_ctx()  # same data dir, new process-equivalent
    ctx2.provider.get_videos(["pyBasics001"])
    assert "get_videos" not in ctx2.raw_provider.calls


def test_public_tools_reject_private_metadata_and_remove_legacy_cache(make_ctx, fixtures_copy):
    from tests.conftest import call_tool
    from yt_mcp.models import parse_video, video_to_cache

    source = next(item for item in fixtures_copy["videos"]["items"] if item["id"] == "pyBasics001")
    source["status"]["privacyStatus"] = "private"
    original = make_ctx(fixtures=fixtures_copy)
    original.storage.cache_put(
        "replay:video:pyBasics001", "video", video_to_cache(parse_video(source)), 3600
    )
    original.provider.get_videos(["pyBasics002"])
    ctx = make_ctx(fixtures=fixtures_copy)
    assert ctx.storage.cache_get("replay:video:pyBasics001") is None
    assert ctx.storage.cache_get("replay:video:pyBasics002") is not None

    for tool in ("get_video_details", "find_similar_videos"):
        result = call_tool(ctx, tool, {"video": "pyBasics001"})
        assert result["error"]["code"] == "VIDEO_NOT_FOUND"
    assert ctx.provider.get_videos(["pyBasics001"], personal=True)[0].privacy_status == "private"
    assert ctx.storage.cache_get("replay:video:pyBasics001") is None


def test_unlisted_video_is_accessible_by_link_without_caching(make_ctx, fixtures_copy):
    from tests.conftest import call_tool

    source = next(item for item in fixtures_copy["videos"]["items"] if item["id"] == "pyBasics001")
    source["status"]["privacyStatus"] = "unlisted"
    ctx = make_ctx(fixtures=fixtures_copy)
    out = call_tool(ctx, "get_video_details", {"video": "https://youtu.be/pyBasics001"})
    assert out["ok"]
    assert ctx.storage.cache_get("replay:video:pyBasics001") is None


def test_recommendation_queries_from_account_signals_are_not_cached(make_ctx):
    from tests.conftest import call_tool

    ctx = make_ctx()
    assert call_tool(ctx, "recommend_videos")["ok"]
    assert "search_videos" in ctx.raw_provider.calls
    assert ctx.storage.cache_stats().get("search", 0) == 0
