---
title: Quota management
type: area
status: active
created: 2026-11-25
updated: 2026-11-28
authors: [Aryan Malik]
tags: [area, quota]
requirements: [FR-7, TQ-5, TQ-6]
---

# Quota management (ongoing responsibility)

Facts: [[youtube-api-quota]]. Decision: ADR-007 (`docs/adr/0007-quota-ledger.md`).

## Rules we follow

1. Every workflow declares a worst-case `QuotaPlan` and calls `ledger.require()` before its
   first provider call ([[FR-7]], [[TQ-6]]).
2. Two buckets: 10,000 units and 100 `search.list` calls per day (Pacific-time days).
3. A reserve (default 200 units) is never planned away, leaving room for manual checks.
4. CI uses fixtures only; the scheduled live workflow has a fixed budget of 20 units and 2
   search calls ([[TQ-5]]).
5. During development use replay mode (`YT_MCP_MODE=replay`, default) and the cache.
6. SQLite reserves both buckets for the workflow and charges each dispatch.
   Retries draw from capacity outside existing reservations. A fully cached
   public workflow can complete after exhaustion. See [[youtube-live-setup-windows]]
   and the regression checks in `tests/e2e/test_quota_preflight.py` and
   `tests/unit/test_quota_cache_storage.py`.
7. Before a live demo: check `get_server_status`, avoid playlists over ~15 videos (about
   800 units), and re-authorise OAuth within 7 days ([[oauth-testing-mode-7-day-expiry]]).
