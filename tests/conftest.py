"""Shared test helpers. All tests use fixtures/replay providers - no network (TQ-5)."""

from __future__ import annotations

import asyncio
import copy
import json
from pathlib import Path
from typing import Any

import pytest

from yt_mcp.auth.replay import ReplayAuth
from yt_mcp.config import Settings
from yt_mcp.context import build_context
from yt_mcp.provider.replay import ReplayProvider, load_fixtures
from yt_mcp.server import create_server

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = load_fixtures(ROOT / "fixtures")


class Clock:
    """Controllable clock for expiry tests."""

    def __init__(self, start: float = 1_795_000_000.0):  # 2026-11-17 (UTC)
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture(autouse=True)
def _isolate_from_real_env_file(monkeypatch, tmp_path):
    """Never load the developer's real ~/.yt-mcp/env (secrets, live mode) during tests."""
    monkeypatch.setenv("YT_MCP_ENV_FILE", str(tmp_path / "no-env-file"))


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(mode="replay", data_dir=tmp_path)


@pytest.fixture
def make_ctx(tmp_path):
    """Factory: make_ctx(auth_state=..., faults=..., fixtures=..., **settings_overrides)."""

    def _make(
        auth_state: str = "granted",
        faults: dict | None = None,
        fail_insert_video_ids: set[str] | None = None,
        fixtures: dict | None = None,
        clock=None,
        **overrides: Any,
    ):
        s = Settings(mode="replay", data_dir=overrides.pop("data_dir", tmp_path), **overrides)
        auth = ReplayAuth(auth_state)
        data = fixtures if fixtures is not None else FIXTURES

        def factory(a, meter):
            return ReplayProvider(
                data, a, meter, faults=faults, fail_insert_video_ids=fail_insert_video_ids
            )

        kwargs = {"provider_factory": factory, "auth": auth}
        if clock is not None:
            kwargs["clock"] = clock
        return build_context(s, **kwargs)

    return _make


@pytest.fixture
def fixtures_copy():
    return copy.deepcopy(FIXTURES)


def call_tool(ctx, name: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
    """Call a tool through the real MCP protocol (in-process client) and return the payload."""
    from mcp import Client

    server = create_server(ctx)

    async def run():
        async with Client(server) as client:
            res = await client.call_tool(name, args or {})
            if res.structured_content is not None:
                payload = res.structured_content
            else:  # SDK-level schema rejection (e.g. wrong JSON type)
                payload = {
                    "ok": False,
                    "error": {"code": "SCHEMA_REJECTED", "message": res.content[0].text},
                }
            assert bool(res.is_error) == (not payload.get("ok")), "isError must match ok flag"
            return payload

    return asyncio.run(run())


def dumps(obj: Any) -> str:
    return json.dumps(obj, default=str)
