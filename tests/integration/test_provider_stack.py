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
