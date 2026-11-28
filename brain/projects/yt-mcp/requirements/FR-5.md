---
title: FR-5 Constraint-based playlist
type: requirement
status: active
created: 2026-11-25
updated: 2026-11-28
tags: [requirement, fr]
---
# FR-5: Constraint-based playlist

**SRS v1.4 summary:** Topic + total duration (+ max per video, language); never exceed limits; ISO 8601 parsing; proposal preview; explicit confirmation; private default; quota pre-check; partial failures; no duplicates; objective metadata only.

**MCP tool(s):** `propose_playlist, create_playlist`

**Evidence notes:** [[playlist-selection-greedy-knapsack]], [[iso8601-durations]], [[prompt-injection-untrusted-metadata]]

**Implementation walkthrough:** [[playlist-write-recovery]]

**Manual live evidence:** [[live-acceptance]]

**Traceability:** see `docs/traceability.md` and [[requirements-map]].
