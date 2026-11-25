"""Application container: wires settings, storage, quota ledger, auth and provider stack.

    services -> CachingProvider -> (LiveProvider | ReplayProvider) -> Meter -> QuotaLedger

Tests build contexts with ``build_context(settings, provider=..., auth=...)`` to inject
replay providers with faults or spies.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .config import Settings
from .quota import QuotaLedger
from .storage import Storage

log = logging.getLogger("yt_mcp")

_PKG = Path(__file__).resolve().parent
_REPO = _PKG.parents[1]


def find_dir(name: str, override: Path | None) -> Path:
    """Locate fixtures/ or skills/: explicit override, repo checkout, then packaged copy."""
    for candidate in (override, _REPO / name, _PKG / f"_{name}"):
        if candidate and Path(candidate).is_dir():
            return Path(candidate)
    raise FileNotFoundError(f"Could not find the '{name}' directory")


class LedgerMeter:
    def __init__(self, ledger: QuotaLedger):
        self.ledger = ledger

    def record(self, method: str, count: int = 1) -> None:
        self.ledger.record(method, count)

    def mark_exhausted(self) -> None:
        self.ledger.mark_exhausted()


@dataclass
class AppContext:
    settings: Settings
    storage: Storage
    ledger: QuotaLedger
    auth: Any
    provider: Any  # CachingProvider around the raw provider
    raw_provider: Any
    clock: Callable[[], float] = time.time
    extras: dict[str, Any] = field(default_factory=dict)


def build_context(
    settings: Settings,
    *,
    provider_factory: Callable[[Any, LedgerMeter], Any] | None = None,
    auth: Any = None,
    storage: Storage | None = None,
    clock: Callable[[], float] = time.time,
) -> AppContext:
    from .provider.cached import CachingProvider

    storage = storage or Storage(settings.db_path)
    ledger = QuotaLedger(storage, settings)
    meter = LedgerMeter(ledger)

    if auth is None:
        if settings.mode == "live":
            from .auth.oauth import GoogleOAuth

            auth = GoogleOAuth(settings)
        else:
            from .auth.replay import ReplayAuth

            auth = ReplayAuth(settings.replay_auth)

    if provider_factory is not None:
        raw = provider_factory(auth, meter)
    elif settings.mode == "live":
        from .provider.live import LiveProvider

        raw = LiveProvider(settings, auth, meter)
    else:
        from .provider.replay import ReplayProvider, load_fixtures

        raw = ReplayProvider(
            load_fixtures(find_dir("fixtures", settings.fixtures_dir)), auth, meter
        )

    provider = CachingProvider(raw, storage, settings)
    return AppContext(settings, storage, ledger, auth, provider, raw, clock)
