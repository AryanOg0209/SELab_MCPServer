---
title: Playlist write recovery
type: project
status: active
created: 2026-11-28
updated: 2026-11-28
tags: [playlist, recovery]
requirements: [FR-5, NFR-3, NFR-4]
ai_assisted: true
---

# Playlist write recovery

Suppose YouTube creates a playlist and the response is lost. SQLite already
records the proposal as creating and binds it to the original channel and
provider mode. The provider reports an uncertain outcome after one POST.

On retry, the server checks confirmation, the proposal hash, authorisation and
channel ownership. It searches the original channel for the proposal marker
and resumes only if it can identify the playlist. Item writes use a durable
in-flight state and are reconciled against existing item IDs. If the earlier
outcome cannot be verified, creation pauses. An empty or failed lookup is
insufficient evidence to repeat a write.

See [[FR-5]], [[NFR-4]], [ADR-0005](../../../docs/adr/0005-proposal-confirmation-gate.md),
and [playlist gate tests](../../../tests/e2e/test_playlist_gate.py).

## Verification boundary

[[live-acceptance]] records successful creation and a same-ID retry on
YouTube after the first write completed. Lost responses, interrupted writes,
and in-flight reconciliation are covered by replay and mocked HTTP tests.
The live run did not simulate an interrupted write.
