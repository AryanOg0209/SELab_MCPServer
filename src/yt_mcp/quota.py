"""Quota ledger (FR-7.2, TQ-6, ADR-007).

Two independent daily buckets are tracked, as stated in SRS 2.5 / 3.3:
  * ``units``  - the shared 10,000-unit pool (reads ~1 unit, inserts 50 units)
  * ``search`` - the separate bucket of 100 ``search.list`` calls

Workflow rule: every service builds a ``QuotaPlan`` (worst-case estimate) and calls
``ledger.require(plan)`` **before** its first provider call. If the plan does not fit the
remaining budget (minus the configured reserve), a ``QUOTA_BUDGET_EXCEEDED`` error is raised
and no API call is made. Actual usage is recorded per request by ``MeteredProvider``.

The ledger is an *estimate*: usage from other apps sharing the Google Cloud project is not
visible, so ``get_server_status`` labels it as such. A real ``quotaExceeded`` response from
YouTube marks the day as exhausted.

Replay mode keeps a separate ledger (``mode='replay'``) so fixture runs never touch the
live estimate (FR-7.4).
"""

from __future__ import annotations

import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .config import Settings
from .errors import quota_budget_exceeded
from .storage import Storage

PACIFIC = ZoneInfo("America/Los_Angeles")  # YouTube quota resets at midnight Pacific Time


def quota_day(now: float | None = None) -> str:
    moment = datetime.fromtimestamp(time.time() if now is None else now, tz=PACIFIC)
    return moment.strftime("%Y-%m-%d")


def next_reset_iso(now: float | None = None) -> str:
    moment = datetime.fromtimestamp(time.time() if now is None else now, tz=PACIFIC)
    tomorrow = (moment + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return tomorrow.isoformat()


@dataclass
class QuotaPlan:
    """Worst-case list of API method calls a workflow intends to make."""

    calls: Counter = field(default_factory=Counter)

    def add(self, method: str, count: int = 1) -> QuotaPlan:
        if count > 0:
            self.calls[method] += count
        return self

    def cost(self, settings: Settings) -> dict[str, int]:
        units = sum(settings.cost(m)["units"] * n for m, n in self.calls.items())
        search = sum(settings.cost(m)["search"] * n for m, n in self.calls.items())
        return {"units": units, "search": search}


class QuotaLedger:
    def __init__(self, storage: Storage, settings: Settings):
        self.storage = storage
        self.settings = settings
        self.mode = settings.mode

    # ---- reading ---------------------------------------------------------------------
    def used(self, now: float | None = None) -> dict[str, int]:
        rows = self.storage.query(
            "SELECT COALESCE(SUM(units),0) AS u, COALESCE(SUM(search_calls),0) AS s "
            "FROM quota_events WHERE quota_day = ? AND mode = ?",
            (quota_day(now), self.mode),
        )
        return {"units": int(rows[0]["u"]), "search": int(rows[0]["s"])}

    def is_exhausted(self, now: float | None = None) -> bool:
        rows = self.storage.query(
            "SELECT exhausted FROM quota_flags WHERE quota_day = ? AND mode = ?",
            (quota_day(now), self.mode),
        )
        return bool(rows and rows[0]["exhausted"])

    def remaining(self, now: float | None = None) -> dict[str, int]:
        """Remaining budget *available for planning* (daily limit - used - reserve)."""
        if self.is_exhausted(now):
            return {"units": 0, "search": 0}
        used = self.used(now)
        return {
            "units": max(
                0,
                self.settings.daily_unit_limit - used["units"] - self.settings.quota_reserve_units,
            ),
            "search": max(0, self.settings.daily_search_limit - used["search"]),
        }

    # ---- planning (pre-flight) ---------------------------------------------------------
    def require(self, plan: QuotaPlan, now: float | None = None) -> dict[str, int]:
        """Raise QUOTA_BUDGET_EXCEEDED unless the whole plan fits. Makes no API call."""
        needed = plan.cost(self.settings)
        remaining = self.remaining(now)
        if needed["units"] > remaining["units"] or needed["search"] > remaining["search"]:
            raise quota_budget_exceeded(needed, remaining)
        return needed

    # ---- recording (per request) -----------------------------------------------------
    def record(self, method: str, count: int = 1, now: float | None = None) -> None:
        cost = self.settings.cost(method)
        self.storage.execute(
            "INSERT INTO quota_events(quota_day, mode, method, units, search_calls, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                quota_day(now),
                self.mode,
                method,
                cost["units"] * count,
                cost["search"] * count,
                time.time() if now is None else now,
            ),
        )

    def mark_exhausted(self, now: float | None = None) -> None:
        self.storage.execute(
            "INSERT OR REPLACE INTO quota_flags(quota_day, mode, exhausted) VALUES (?, ?, 1)",
            (quota_day(now), self.mode),
        )

    def by_method(self, now: float | None = None) -> dict[str, dict[str, int]]:
        rows = self.storage.query(
            "SELECT method, COUNT(*) AS calls, SUM(units) AS units, SUM(search_calls) AS s "
            "FROM quota_events WHERE quota_day = ? AND mode = ? GROUP BY method",
            (quota_day(now), self.mode),
        )
        return {
            r["method"]: {"calls": r["calls"], "units": r["units"], "search_calls": r["s"]}
            for r in rows
        }

    def summary(self, now: float | None = None) -> dict:
        used = self.used(now)
        return {
            "mode": self.mode,
            "quota_day_pacific": quota_day(now),
            "resets_at": next_reset_iso(now),
            "units": {
                "daily_limit": self.settings.daily_unit_limit,
                "used": used["units"],
                "reserve": self.settings.quota_reserve_units,
                "available_for_requests": self.remaining(now)["units"],
            },
            "search_calls": {
                "daily_limit": self.settings.daily_search_limit,
                "used": used["search"],
                "available_for_requests": self.remaining(now)["search"],
            },
            "exhausted_flag": self.is_exhausted(now),
            "by_method": self.by_method(now),
            "note": "Application-side estimate of this server's own usage. Check the Google "
            "Cloud console for the project's authoritative quota.",
        }
