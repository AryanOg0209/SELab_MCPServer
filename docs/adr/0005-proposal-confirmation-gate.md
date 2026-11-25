# ADR-0005: Playlist proposal store, confirmation gate and idempotent creation

- **Status:** Proposed (implemented in v0.4.0)
- **Date:** 2026-11-25
- **Deciders:** Kabir Ahuja, Aryan Malik, Naman Jindal
- **Requirements:** FR-5.3 - FR-5.6, NFR-3, NFR-4, NFR-6, security testing

## Context

`create_playlist` is the only write. The AI client relays user confirmation, but video text
may contain injected instructions ([[prompt-injection-untrusted-metadata]]). Writes cost
50 units each and can fail midway; a retry must never create a second playlist.

## Decision

1. `propose_playlist` stores the proposal (title, privacy, ordered videos, constraints) in
   SQLite with a random 128-bit `proposal_id`, a SHA-256 `proposal_hash` of the canonical JSON
   and an expiry (default 30 min). It writes nothing to YouTube.
2. `create_playlist(proposal_id, proposal_hash, confirmed)` accepts only a JSON boolean
   (`StrictBool`) and the service checks `confirmed is True`. It rejects absent
   (`PROPOSAL_NOT_FOUND`), changed (hash mismatch or tampered row: `PROPOSAL_CHANGED`) and
   expired (`PROPOSAL_EXPIRED`) proposals.
3. Then: write scope, channel exists (`NO_CHANNEL`), quota pre-check for **all** writes,
   `playlists.insert` (privacy from the proposal, default private), one
   `playlistItems.insert` per video.
4. Idempotency: per-item state (`pending/inserted/failed/skipped`). `created` -> return the
   existing playlist; `partially_created` -> resume into the same playlist after checking
   which items already exist; status `creating` without an ID (crash) -> find the playlist by
   the marker `[yt-mcp proposal <id>]` in its description before creating anything.
5. Stop inserting after quota/auth/rate-limit errors and report the rest as `skipped`.

## Consequences

- A hostile title cannot produce a boolean argument nor a valid hash for a different proposal.
- Changing anything (videos, privacy, title) requires a new proposal and a new confirmation.
- Tests: `tests/e2e/test_playlist_gate.py`, `tests/security/test_security.py`.

## Evidence

- [[prompt-injection-untrusted-metadata]] - server-enforced confirmation, strict types
- [[playlist-selection-greedy-knapsack]] - selection never exceeds limits, reports shortfall
- [[youtube-api-quota]] - write costs (50 units each)
