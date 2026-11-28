"""TQ-1: quota ledger (FR-7.2), cache TTLs (FR-7.3, NFR-7), configuration."""

import pytest

from yt_mcp.config import MAX_CACHE_TTL_SECONDS, Settings
from yt_mcp.errors import YtMcpError
from yt_mcp.quota import QuotaLedger, QuotaPlan, next_reset_iso, quota_day
from yt_mcp.storage import Storage


@pytest.fixture
def store(tmp_path):
    return Storage(tmp_path / "db.sqlite3")


def test_plan_cost_uses_two_buckets():
    s = Settings()
    plan = QuotaPlan().add("videos.list", 2).add("search.list", 3).add("playlistItems.insert", 4)
    assert plan.cost(s) == {"units": 2 + 200, "search": 3}


def test_require_rejects_without_side_effects(store):
    s = Settings(daily_unit_limit=300, quota_reserve_units=50)
    ledger = QuotaLedger(store, s)
    ledger.require(QuotaPlan().add("playlists.insert").add("playlistItems.insert", 4))  # 250 ok
    with pytest.raises(YtMcpError) as exc:
        ledger.require(QuotaPlan().add("playlists.insert").add("playlistItems.insert", 5))  # 300
    assert exc.value.code == "QUOTA_BUDGET_EXCEEDED"
    assert exc.value.details["remaining"]["units"] == 250
    assert ledger.used() == {"units": 0, "search": 0}


def test_search_bucket_separate(store):
    s = Settings(daily_search_limit=2)
    ledger = QuotaLedger(store, s)
    ledger.record("search.list", 2)
    assert ledger.remaining()["search"] == 0
    assert ledger.remaining()["units"] == s.daily_unit_limit - s.quota_reserve_units
    with pytest.raises(YtMcpError):
        ledger.require(QuotaPlan().add("search.list"))


def test_record_and_exhausted_flag(store):
    ledger = QuotaLedger(store, Settings())
    ledger.record("videos.list")
    ledger.record("playlists.insert")
    assert ledger.used()["units"] == 51
    assert ledger.by_method()["playlists.insert"]["units"] == 50
    ledger.mark_exhausted()
    assert ledger.remaining() == {"units": 0, "search": 0}
    assert ledger.summary()["exhausted_flag"] is True


def test_modes_have_separate_ledgers(store):
    live = QuotaLedger(store, Settings(mode="live"))
    replay = QuotaLedger(store, Settings(mode="replay"))
    replay.record("playlists.insert")
    assert live.used()["units"] == 0  # fixture runs never consume the live estimate (FR-7.4)


def test_quota_day_is_pacific():
    # 2026-11-25 07:30 UTC == 2026-11-24 23:30 PST
    assert quota_day(1795591800.0) == "2026-11-24"
    assert next_reset_iso(1795591800.0).startswith("2026-11-25T00:00:00-08:00")


def test_cache_ttl_and_purge(store):
    store.cache_put("k", "video", {"a": 1}, 100)
    assert store.cache_get("k") == {"a": 1}
    import time

    assert store.cache_get("k", now=time.time() + 101) is None
    store.cache_put("old", "video", {}, 10**9)
    assert (
        store.cache_purge_expired(
            MAX_CACHE_TTL_SECONDS, now=time.time() + MAX_CACHE_TTL_SECONDS + 1
        )
        == 1
    )


def test_ttls_clamped_to_30_days():
    s = Settings(cache_ttls={"video": 10**9, "search": -5})
    assert s.cache_ttls["video"] == MAX_CACHE_TTL_SECONDS
    assert s.cache_ttls["search"] == 0


def test_settings_from_env(monkeypatch, tmp_path):
    monkeypatch.setenv("YT_MCP_MODE", "live")
    monkeypatch.setenv("YT_MCP_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("YT_MCP_HTTP_RETRIES", "9")
    monkeypatch.setenv("YT_MCP_CACHE_TTL_VIDEO", "99999999")
    s = Settings.from_env()
    assert s.mode == "live" and s.http_max_retries == 2  # NFR-1 cap
    assert s.cache_ttls["video"] == MAX_CACHE_TTL_SECONDS
    monkeypatch.setenv("YT_MCP_MODE", "bogus")
    with pytest.raises(ValueError):
        Settings.from_env()


def test_env_file_loads_only_yt_mcp_keys_and_env_wins(monkeypatch, tmp_path):
    from yt_mcp.config import load_env_file

    f = tmp_path / "env"
    f.write_text(
        '# comment\nexport YT_MCP_DAILY_UNIT_LIMIT="1234"\nexport YT_MCP_MODE=live\n'
        "export OTHER_SECRET=x\nYT_MCP_PROPOSAL_TTL='99'\n"
    )
    monkeypatch.setenv("YT_MCP_MODE", "replay")  # already set -> not overridden
    for k in ("YT_MCP_DAILY_UNIT_LIMIT", "YT_MCP_PROPOSAL_TTL", "OTHER_SECRET"):
        monkeypatch.delenv(k, raising=False)
    loaded = load_env_file(str(f))
    assert sorted(loaded) == ["YT_MCP_DAILY_UNIT_LIMIT", "YT_MCP_PROPOSAL_TTL"]
    monkeypatch.setenv("YT_MCP_ENV_FILE", str(f))
    s = Settings.from_env()
    assert s.daily_unit_limit == 1234 and s.proposal_ttl_seconds == 99 and s.mode == "replay"
    import os

    assert "OTHER_SECRET" not in os.environ


def test_reservation_is_shared_and_retry_uses_only_free_quota(tmp_path):
    settings = Settings(daily_unit_limit=2, quota_reserve_units=0)
    path = tmp_path / "shared.db"
    first = QuotaLedger(Storage(path), settings)
    second = QuotaLedger(Storage(path), settings)
    plan = QuotaPlan().add("videos.list", 2)

    def run():
        first.require(plan)
        with pytest.raises(YtMcpError, match="budget"):
            second.record("videos.list")
        first.record("videos.list")
        with pytest.raises(YtMcpError, match="budget"):
            first.record("videos.list", retry=True)

    first.run_workflow(run)
    assert second.used()["units"] == 1
    second.record("videos.list")
    assert first.used()["units"] == 2


def test_reservation_expires_at_quota_rollover(store):
    ledger = QuotaLedger(store, Settings())
    before_midnight = 1795593599

    def run():
        ledger.require(QuotaPlan().add("videos.list"), now=before_midnight)
        with pytest.raises(YtMcpError, match="budget"):
            ledger.record("videos.list", now=before_midnight + 1)

    ledger.run_workflow(run)
    assert ledger.used(before_midnight + 1)["units"] == 0


def test_http_timeout_and_retries_are_capped():
    settings = Settings(http_timeout_seconds=60, http_max_retries=9)
    assert settings.http_timeout_seconds == 10
    assert settings.http_max_retries == 2
    with pytest.raises(ValueError, match="positive"):
        Settings(http_timeout_seconds=float("nan"))


def test_idle_server_purges_untouched_cache_rows(make_ctx):
    import time

    ctx = make_ctx()
    now = time.time()
    ctx.storage.execute(
        "INSERT INTO cache_entries VALUES (?, ?, ?, ?, ?)",
        ("idle", "video", "{}", now, now + 0.05),
    )
    ctx.ledger.record("videos.list")
    with ctx.maintain_cache():
        deadline = time.monotonic() + 2
        while ctx.storage.cache_stats() and time.monotonic() < deadline:
            time.sleep(0.01)
    assert ctx.storage.cache_stats() == {}
    assert ctx.ledger.used()["units"] == 1


def test_existing_proposal_database_migrates_without_rewriting_hash(tmp_path):
    import sqlite3

    path = tmp_path / "legacy.sqlite3"
    with sqlite3.connect(path) as conn:
        conn.execute(
            "CREATE TABLE proposals (proposal_id TEXT PRIMARY KEY, content_json TEXT NOT NULL, "
            "content_hash TEXT NOT NULL, status TEXT NOT NULL, created_at REAL NOT NULL, "
            "expires_at REAL NOT NULL, playlist_id TEXT, updated_at REAL NOT NULL)"
        )
        conn.execute(
            "INSERT INTO proposals VALUES ('legacy', '{}', 'original-hash', 'proposed', 0, 1, NULL, 0)"
        )
    storage = Storage(path)
    row = storage.query("SELECT content_hash, mode, owner_channel FROM proposals")[0]
    assert tuple(row) == ("original-hash", None, None)
    storage.close()
