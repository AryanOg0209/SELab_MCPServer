"""Runtime configuration (FR-7.2, FR-7.3, NFR-1, NFR-2, SRS 3.3 "values are held in configuration").

All settings come from environment variables so that no secret is ever written to the
repository (NFR-5). ``Settings.from_env()`` is the only place that reads the environment.

Quota costs, limits, TTLs, timeouts and scoring weights are all configurable; their defaults
match the SRS and the decisions recorded in docs/adr/.
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass, field
from pathlib import Path

MAX_CACHE_TTL_SECONDS = 30 * 24 * 3600  # NFR-7 / YouTube policy: cached API data <= 30 days

# Reference quota costs (SRS 3.3). "units" = shared 10,000/day pool,
# "search" = separate search.list call bucket (100/day).
DEFAULT_COSTS: dict[str, dict[str, int]] = {
    "videos.list": {"units": 1, "search": 0},
    "channels.list": {"units": 1, "search": 0},
    "subscriptions.list": {"units": 1, "search": 0},
    "playlists.list": {"units": 1, "search": 0},
    "playlistItems.list": {"units": 1, "search": 0},
    "search.list": {"units": 0, "search": 1},
    "playlists.insert": {"units": 50, "search": 0},
    "playlistItems.insert": {"units": 50, "search": 0},
}

# Cache TTL per resource kind (ADR-003). All are clamped to MAX_CACHE_TTL_SECONDS.
DEFAULT_CACHE_TTLS: dict[str, int] = {
    "video": 24 * 3600,  # metadata changes rarely; refresh daily
    "channel": 7 * 24 * 3600,  # channel profile changes rarely
    "search": 6 * 3600,  # search results drift quickly
    "uploads": 12 * 3600,  # recent uploads list
}

# Similarity weights (ADR-004). Renormalised when a feature is unavailable.
DEFAULT_VIDEO_WEIGHTS = {"text": 0.55, "tags": 0.20, "category": 0.15, "duration": 0.10}
DEFAULT_CHANNEL_WEIGHTS = {"text": 0.70, "topics": 0.20, "size": 0.10}


def load_env_file(path: str | None = None) -> list[str]:
    """Load ``YT_MCP_*`` settings from a private env file (default ``~/.yt-mcp/env``).

    Lets MCP clients start the server without copying secrets into their own config files.
    Lines look like ``export YT_MCP_API_KEY="..."``. Variables already set in the
    environment win. Returns the names loaded (never the values).
    """
    target = Path(path or os.environ.get("YT_MCP_ENV_FILE") or Path.home() / ".yt-mcp" / "env")
    target = target.expanduser()
    if not target.is_file():
        return []
    loaded = []
    for line in target.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.removeprefix("export ").partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key.startswith("YT_MCP_") and key not in os.environ:
            os.environ[key] = os.path.expandvars(value)
            loaded.append(key)
    return loaded


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:  # fail fast with a clear message
        raise ValueError(f"Environment variable {name} must be an integer, got {raw!r}") from exc


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return float(raw)


@dataclass
class Settings:
    mode: str = "replay"  # "replay" (fixtures, no network) or "live" (YouTube Data API v3)
    data_dir: Path = field(default_factory=lambda: Path.home() / ".yt-mcp")
    fixtures_dir: Path | None = None
    skills_dir: Path | None = None

    # Credentials: values are read from env / files outside the repo; never logged (NFR-5).
    api_key: str | None = None
    client_secrets_file: Path | None = None
    replay_auth: str = "granted"  # replay-mode account state: granted|readonly|none|no_channel

    # Quota (FR-7.2)
    daily_unit_limit: int = 10_000
    daily_search_limit: int = 100
    quota_reserve_units: int = 200  # never plan to spend the last N units
    costs: dict[str, dict[str, int]] = field(default_factory=lambda: dict(DEFAULT_COSTS))

    # Network (NFR-1)
    http_timeout_seconds: float = 10.0
    http_max_retries: int = 2

    # Cache (FR-7.3, NFR-7)
    cache_ttls: dict[str, int] = field(default_factory=lambda: dict(DEFAULT_CACHE_TTLS))

    # Proposals (FR-5.4)
    proposal_ttl_seconds: int = 30 * 60

    # Ranking (ADR-004)
    video_weights: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_VIDEO_WEIGHTS))
    channel_weights: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_CHANNEL_WEIGHTS))
    min_similarity: float = 0.05
    min_topic_relevance: float = 0.05
    min_topic_coverage: float = 0.6  # share of topic terms a playlist video must contain
    min_video_seconds: int = 60  # playlist quality filter: skip Shorts/clips (ADR-0004)

    def __post_init__(self) -> None:
        if self.mode not in ("replay", "live"):
            raise ValueError("YT_MCP_MODE must be 'replay' or 'live'")
        if not math.isfinite(self.http_timeout_seconds) or self.http_timeout_seconds <= 0:
            raise ValueError("YT_MCP_HTTP_TIMEOUT must be a positive number")
        self.http_timeout_seconds = min(self.http_timeout_seconds, 10.0)
        self.http_max_retries = max(0, min(self.http_max_retries, 2))
        if min(self.daily_unit_limit, self.daily_search_limit, self.quota_reserve_units) < 0:
            raise ValueError("YouTube quota limits and reserves must be non-negative")
        if any(value < 0 for cost in self.costs.values() for value in cost.values()):
            raise ValueError("YouTube quota costs must be non-negative")
        self.data_dir = Path(self.data_dir)
        # Clamp every TTL to the 30-day maximum (NFR-7).
        self.cache_ttls = {
            k: max(0, min(int(v), MAX_CACHE_TTL_SECONDS)) for k, v in self.cache_ttls.items()
        }

    @property
    def db_path(self) -> Path:
        return self.data_dir / "yt_mcp.sqlite3"

    @property
    def token_path(self) -> Path:
        return self.data_dir / "oauth_token.json"

    def cost(self, method: str) -> dict[str, int]:
        return self.costs.get(method, {"units": 1, "search": 0})

    @classmethod
    def from_env(cls) -> Settings:
        load_env_file()
        env = os.environ
        ttls = dict(DEFAULT_CACHE_TTLS)
        for kind in ttls:
            ttls[kind] = _env_int(f"YT_MCP_CACHE_TTL_{kind.upper()}", ttls[kind])
        costs = {k: dict(v) for k, v in DEFAULT_COSTS.items()}
        costs["search.list"]["units"] = _env_int(
            "YT_MCP_COST_SEARCH_UNITS", costs["search.list"]["units"]
        )
        secrets = env.get("YT_MCP_CLIENT_SECRETS")
        fixtures = env.get("YT_MCP_FIXTURES_DIR")
        skills = env.get("YT_MCP_SKILLS_DIR")
        return cls(
            mode=env.get("YT_MCP_MODE", "replay").strip().lower(),
            data_dir=Path(env.get("YT_MCP_DATA_DIR", str(Path.home() / ".yt-mcp"))).expanduser(),
            fixtures_dir=Path(fixtures) if fixtures else None,
            skills_dir=Path(skills) if skills else None,
            api_key=env.get("YT_MCP_API_KEY") or None,
            client_secrets_file=Path(secrets).expanduser() if secrets else None,
            replay_auth=env.get("YT_MCP_REPLAY_AUTH", "granted"),
            daily_unit_limit=_env_int("YT_MCP_DAILY_UNIT_LIMIT", 10_000),
            daily_search_limit=_env_int("YT_MCP_DAILY_SEARCH_LIMIT", 100),
            quota_reserve_units=_env_int("YT_MCP_QUOTA_RESERVE_UNITS", 200),
            costs=costs,
            http_timeout_seconds=_env_float("YT_MCP_HTTP_TIMEOUT", 10.0),
            http_max_retries=min(_env_int("YT_MCP_HTTP_RETRIES", 2), 2),  # NFR-1: at most 2
            cache_ttls=ttls,
            proposal_ttl_seconds=_env_int("YT_MCP_PROPOSAL_TTL", 30 * 60),
            min_video_seconds=_env_int("YT_MCP_MIN_VIDEO_SECONDS", 60),
        )
