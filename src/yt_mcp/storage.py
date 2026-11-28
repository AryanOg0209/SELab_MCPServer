"""SQLite persistence: cache, quota ledger and playlist proposals (Figure 2.1 "Cache layer and
SQLite"; ADR-003). Schema is documented as an ER diagram in docs/design/architecture.md.

Tokens are NOT stored here; they live in a separate permission-restricted file (auth/tokens.py).
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

from .config import MAX_CACHE_TTL_SECONDS

SCHEMA = """
CREATE TABLE IF NOT EXISTS cache_entries (
    cache_key   TEXT PRIMARY KEY,
    kind        TEXT NOT NULL,
    value_json  TEXT NOT NULL,
    fetched_at  REAL NOT NULL,
    expires_at  REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_cache_expires ON cache_entries(expires_at);

CREATE TABLE IF NOT EXISTS quota_events (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    quota_day     TEXT NOT NULL,
    mode          TEXT NOT NULL,
    method        TEXT NOT NULL,
    units         INTEGER NOT NULL,
    search_calls  INTEGER NOT NULL,
    created_at    REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_quota_day ON quota_events(quota_day, mode);

CREATE TABLE IF NOT EXISTS quota_flags (
    quota_day  TEXT NOT NULL,
    mode       TEXT NOT NULL,
    exhausted  INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (quota_day, mode)
);

CREATE TABLE IF NOT EXISTS quota_reservations (
    reservation_id TEXT PRIMARY KEY,
    quota_day      TEXT NOT NULL,
    mode           TEXT NOT NULL,
    units          INTEGER NOT NULL,
    search_calls   INTEGER NOT NULL,
    expires_at     REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_quota_reservations ON quota_reservations(mode, quota_day);

CREATE TABLE IF NOT EXISTS proposals (
    proposal_id     TEXT PRIMARY KEY,
    content_json    TEXT NOT NULL,
    content_hash    TEXT NOT NULL,
    status          TEXT NOT NULL,
    created_at      REAL NOT NULL,
    expires_at      REAL NOT NULL,
    playlist_id     TEXT,
    updated_at      REAL NOT NULL,
    mode            TEXT,
    owner_channel   TEXT
);

CREATE TABLE IF NOT EXISTS proposal_items (
    proposal_id  TEXT NOT NULL REFERENCES proposals(proposal_id),
    position     INTEGER NOT NULL,
    video_id     TEXT NOT NULL,
    state        TEXT NOT NULL DEFAULT 'pending',
    error_code   TEXT,
    PRIMARY KEY (proposal_id, position)
);
"""


class Storage:
    """Small thread-safe wrapper around one SQLite connection."""

    def __init__(self, path: Path | str):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.cache_changed = threading.Event()
        self._conn = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.executescript(SCHEMA)
        with self.transaction():
            columns = {row["name"] for row in self.query("PRAGMA table_info(proposals)")}
            if "mode" not in columns:
                self.execute("ALTER TABLE proposals ADD COLUMN mode TEXT")
            if "owner_channel" not in columns:
                self.execute("ALTER TABLE proposals ADD COLUMN owner_channel TEXT")

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # ---- generic helpers -------------------------------------------------------------
    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> sqlite3.Cursor:
        with self._lock:
            return self._conn.execute(sql, params)

    def query(self, sql: str, params: tuple[Any, ...] = ()) -> list[sqlite3.Row]:
        with self._lock:
            return list(self._conn.execute(sql, params).fetchall())

    def transaction(self):
        return _Tx(self)

    # ---- cache -----------------------------------------------------------------------
    def cache_get(self, key: str, now: float | None = None) -> Any | None:
        now = time.time() if now is None else now
        rows = self.query(
            "SELECT value_json, expires_at, fetched_at FROM cache_entries WHERE cache_key = ?",
            (key,),
        )
        if not rows:
            return None
        oldest = now - MAX_CACHE_TTL_SECONDS
        if rows[0]["expires_at"] <= now or rows[0]["fetched_at"] <= oldest:
            self.execute(
                "DELETE FROM cache_entries WHERE cache_key = ? AND (expires_at <= ? OR fetched_at <= ?)",
                (key, now, oldest),
            )
            return None
        return json.loads(rows[0]["value_json"])

    def cache_put(self, key: str, kind: str, value: Any, ttl_seconds: int) -> None:
        if ttl_seconds <= 0:
            return
        now = time.time()
        self.execute(
            "INSERT OR REPLACE INTO cache_entries(cache_key, kind, value_json, fetched_at, "
            "expires_at) VALUES (?, ?, ?, ?, ?)",
            (key, kind, json.dumps(value), now, now + min(ttl_seconds, MAX_CACHE_TTL_SECONDS)),
        )
        self.cache_changed.set()

    def cache_purge_expired(self, max_age_seconds: int, now: float | None = None) -> int:
        """Delete expired entries and anything older than the absolute maximum (NFR-7)."""
        now = time.time() if now is None else now
        cur = self.execute(
            "DELETE FROM cache_entries WHERE expires_at <= ? OR fetched_at <= ?",
            (now, now - max_age_seconds),
        )
        return cur.rowcount

    def cache_purge_non_public_videos(self) -> None:
        """Remove legacy video entries without an explicit public status (NFR-7)."""
        self.execute(
            "DELETE FROM cache_entries WHERE kind = 'video' AND "
            "CASE WHEN json_valid(value_json) THEN "
            "json_extract(value_json, '$.privacy_status') IS NOT 'public' ELSE 1 END"
        )

    def cache_next_expiry(self, max_age_seconds: int) -> float | None:
        return self.query(
            "SELECT MIN(MIN(expires_at, fetched_at + ?)) AS expiry FROM cache_entries",
            (max_age_seconds,),
        )[0]["expiry"]

    def cache_stats(self) -> dict[str, int]:
        rows = self.query("SELECT kind, COUNT(*) AS n FROM cache_entries GROUP BY kind")
        return {r["kind"]: r["n"] for r in rows}


class _Tx:
    def __init__(self, storage: Storage):
        self.storage = storage

    def __enter__(self) -> Storage:
        self.storage._lock.acquire()
        try:
            self.storage._conn.execute("BEGIN IMMEDIATE")
        except sqlite3.Error:
            self.storage._lock.release()
            raise
        return self.storage

    def __exit__(self, exc_type, exc, tb) -> None:
        try:
            self.storage._conn.execute("ROLLBACK" if exc_type else "COMMIT")
        finally:
            self.storage._lock.release()
