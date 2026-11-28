"""Quota ledger (FR-7.2, TQ-6, ADR-007).

Two independent daily buckets are tracked, as stated in SRS 2.5 / 3.3:
  * ``units``  - the shared 10,000-unit pool (reads ~1 unit, inserts 50 units)
  * ``search`` - the separate bucket of 100 ``search.list`` calls

Workflow rule: every service builds a ``QuotaPlan`` (worst-case estimate) and calls
``ledger.require(plan)`` **before** its first provider call. If the plan does not fit the
remaining budget (minus the configured reserve), a ``QUOTA_BUDGET_EXCEEDED`` error is raised
and no API call is made. Each dispatched attempt is charged against the ledger.

The ledger is an *estimate*: usage from other apps sharing the Google Cloud project is not
visible, so ``get_server_status`` labels it as such. A real ``quotaExceeded`` response from
YouTube marks the day as exhausted.

Replay mode keeps a separate ledger (``mode='replay'``) so fixture runs never touch the
live estimate (FR-7.4).
"""

from __future__ import annotations

import time
from collections import Counter
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import wraps
from uuid import uuid4
from zoneinfo import ZoneInfo

from .config import Settings
from .errors import YtMcpError, quota_budget_exceeded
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


@dataclass
class _Workflow:
    reservation_id: str = field(default_factory=lambda: uuid4().hex)
    cache_error: YtMcpError | None = None


def quota_workflow(fn):
    """Keep a reservation scoped to one service invocation, including direct calls."""

    @wraps(fn)
    def run(ctx, *args, **kwargs):
        with ctx.provider.cache_snapshot():
            return ctx.ledger.run_workflow(fn, ctx, *args, **kwargs)

    return run


class QuotaLedger:
    def __init__(self, storage: Storage, settings: Settings):
        self.storage = storage
        self.settings = settings
        self.mode = settings.mode
        self._workflow: ContextVar[_Workflow | None] = ContextVar("quota_workflow", default=None)

    def run_workflow(self, fn, *args, **kwargs):
        workflow = _Workflow()
        token = self._workflow.set(workflow)
        try:
            return fn(*args, **kwargs)
        finally:
            self._workflow.reset(token)
            self.storage.execute(
                "DELETE FROM quota_reservations WHERE reservation_id = ?",
                (workflow.reservation_id,),
            )

    def require_network(self) -> None:
        workflow = self._workflow.get()
        if workflow and workflow.cache_error:
            raise workflow.cache_error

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
        stamp = time.time() if now is None else now
        used = self.used(stamp)
        reserved = self.storage.query(
            "SELECT COALESCE(SUM(units), 0) AS units, COALESCE(SUM(search_calls), 0) AS search "
            "FROM quota_reservations WHERE mode = ? AND quota_day = ? AND expires_at > ?",
            (self.mode, quota_day(stamp), stamp),
        )[0]
        return {
            "units": max(
                0,
                self.settings.daily_unit_limit
                - used["units"]
                - self.settings.quota_reserve_units
                - reserved["units"],
            ),
            "search": max(
                0, self.settings.daily_search_limit - used["search"] - reserved["search"]
            ),
        }

    # ---- planning (pre-flight) ---------------------------------------------------------
    def require(
        self, plan: QuotaPlan, now: float | None = None, *, allow_cache_only: bool = False
    ) -> dict[str, int]:
        """Reserve both quota buckets before a service can dispatch requests."""
        stamp = time.time() if now is None else now
        needed = plan.cost(self.settings)
        workflow = self._workflow.get()
        with self.storage.transaction():
            remaining = self.remaining(stamp)
            if any(needed[key] > remaining[key] for key in needed):
                error = quota_budget_exceeded(needed, remaining)
                if workflow and allow_cache_only:
                    workflow.cache_error = error
                    return {"units": 0, "search": 0}
                raise error
            if workflow:
                self.storage.execute(
                    "DELETE FROM quota_reservations WHERE expires_at <= ?", (stamp,)
                )
                self.storage.execute(
                    "INSERT INTO quota_reservations VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        workflow.reservation_id,
                        quota_day(stamp),
                        self.mode,
                        needed["units"],
                        needed["search"],
                        stamp + 900,
                    ),
                )
        return needed

    def record(
        self, method: str, count: int = 1, now: float | None = None, *, retry: bool = False
    ) -> None:
        """Charge an attempt atomically before dispatch. Retry costs use free capacity."""
        self.require_network()
        stamp = time.time() if now is None else now
        day = quota_day(stamp)
        cost = self.settings.cost(method)
        needed = {key: cost[key] * count for key in ("units", "search")}
        workflow = self._workflow.get()
        with self.storage.transaction():
            free = self.remaining(stamp)
            reserved = {"units": 0, "search": 0}
            if workflow:
                rows = self.storage.query(
                    "SELECT units, search_calls FROM quota_reservations "
                    "WHERE reservation_id = ? AND quota_day = ? AND expires_at > ?",
                    (workflow.reservation_id, day, stamp),
                )
                if not rows:
                    raise quota_budget_exceeded(needed, {"units": 0, "search": 0}, dispatch=True)
                if not retry:
                    reserved = {"units": rows[0]["units"], "search": rows[0]["search_calls"]}
            available = {key: free[key] + reserved[key] for key in needed}
            if self.is_exhausted(stamp) or any(needed[key] > available[key] for key in needed):
                raise quota_budget_exceeded(needed, available, dispatch=True)
            if workflow and not retry:
                self.storage.execute(
                    "UPDATE quota_reservations SET units = units - ?, search_calls = search_calls - ? "
                    "WHERE reservation_id = ?",
                    (*(min(needed[key], reserved[key]) for key in needed), workflow.reservation_id),
                )
            self.storage.execute(
                "INSERT INTO quota_events(quota_day, mode, method, units, search_calls, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (day, self.mode, method, needed["units"], needed["search"], stamp),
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
