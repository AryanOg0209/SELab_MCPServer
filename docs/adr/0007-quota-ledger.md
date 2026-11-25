# ADR-0007: Quota ledger with two buckets and worst-case pre-flight plans

- **Status:** Proposed (implemented in v0.4.0)
- **Date:** 2026-11-25
- **Deciders:** Kabir Ahuja, Aryan Malik, Naman Jindal
- **Requirements:** FR-7.2, FR-5.5, TQ-6, NFR-2, Appendix C (quota-reserve configuration)

## Context

Daily limits: 10,000 units plus a separate 100 `search.list` calls; inserts cost 50 units
([[youtube-api-quota]]). FR-7.2 requires rejecting a planned workflow **before calling the
API** if it would exceed the remaining budget.

## Decision

- `QuotaLedger` stores each API request in `quota_events` (day in Pacific Time, mode, method,
  units, search calls). The provider's `Meter` records every request that reaches YouTube.
- Every workflow builds a **worst-case** `QuotaPlan` (e.g. FR-1: 1 `videos.list` + 1
  `search.list` + 1 batched `videos.list`) and calls `ledger.require(plan)` first.
- Remaining = limit - used - reserve (default reserve 200 units).
- A real `quotaExceeded` response marks the day exhausted.
- Replay mode has its own ledger so fixture runs never consume the live estimate.

## Consequences

- Conservative: a request that could have been served from cache may be rejected when the
  budget is almost exhausted. Accepted for simplicity and predictability.
- The ledger is an estimate (other apps on the same Cloud project are invisible); the status
  tool says so.
- Tests: `tests/e2e/test_quota_preflight.py` (TQ-6), `tests/unit/test_quota_cache_storage.py`.

## Evidence

- [[youtube-api-quota]] - costs, buckets, Pacific reset
- [[youtube-api-error-reasons]] - `quotaExceeded` semantics
