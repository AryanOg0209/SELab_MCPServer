# ADR-0003: Local persistence in SQLite and cache TTL per resource kind

- **Status:** Proposed (implemented in v0.4.0)
- **Date:** 2026-11-25
- **Deciders:** Kabir Ahuja, Aryan Malik, Naman Jindal
- **Requirements:** FR-7.3, FR-7.4, NFR-1, NFR-2, NFR-7, Appendix C (cache/data store, TTL)

## Context

We must cache permitted metadata to save quota and answer without network calls
([[youtube-api-quota]]), but cached API data must be deleted or refreshed within 30 days and
personal data must not be retained beyond need ([[youtube-developer-policies-caching]]).
Proposals and the quota ledger must survive a server restart (Figure 2.1, B3).

## Options considered

1. **In-memory dicts** - simplest; lost on restart, so the ledger and proposals would reset.
2. **JSON files** - persistent; no transactions, awkward concurrent updates.
3. **SQLite (stdlib)** - single file, transactions, indexes, zero install.

## Decision

SQLite file at `~/.yt-mcp/yt_mcp.sqlite3` (outside the repo) with tables `cache_entries`,
`quota_events`, `quota_flags`, `proposals`, `proposal_items` (ER diagram in
`docs/design/architecture.md`). Tokens are stored separately (0600 JSON file).

TTL per kind (seconds, overridable by `YT_MCP_CACHE_TTL_<KIND>`), clamped to 30 days:

| Kind | TTL | Reason |
|---|---|---|
| `video` | 24 h | titles/tags/duration rarely change |
| `channel` | 7 days | profiles change rarely |
| `search` | 6 h | result sets drift quickly |
| `uploads` | 12 h | channels publish often |
| personal data | not cached | NFR-7 |

Expired rows are deleted on read and purged at start-up, including anything older than 30 days.

## Consequences

- Repeated development runs reuse cached data (FR-7.4); replay and live entries are
  namespaced so fixtures never pollute live answers.
- Tests: `tests/unit/test_quota_cache_storage.py`, `tests/integration/test_provider_stack.py`.

## Evidence

- [[youtube-developer-policies-caching]] - 30-day limit, deletion on revocation
- [[youtube-api-quota]] - cost of repeated reads
