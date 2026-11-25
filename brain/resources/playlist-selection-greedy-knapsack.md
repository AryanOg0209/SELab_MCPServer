---
title: Playlist selection with a greedy fill under constraints
type: research
status: distilled
created: 2026-11-25
updated: 2026-11-25
authors: [Naman Jindal]
tags: [algorithm, playlist]
requirements: [FR-5, NFR-4, TQ-1]
sources: [https://en.wikipedia.org/wiki/Knapsack_problem]
ai_assisted: true
---
# Playlist selection with a greedy fill under constraints

## Key points

- Choosing videos that maximise relevance without exceeding a total duration is a **0/1 knapsack** problem (NP-hard in general; dynamic programming is pseudo-polynomial, O(n * W)).
- A **greedy** pass in relevance order, adding a video only if it still fits, is simple and deterministic. It never exceeds the limit, but it is not always optimal at filling the time.
- With about 50 candidates and the requirement to *explain* choices, greedy-by-relevance plus a clear shortfall report is easier to defend than DP.
- Ties must be broken by objective fields (duration, ID), never popularity ([[FR-5]] 5.8).

## Implications for YT-MCP

- `services/playlist.select_videos` filters first: available, has a duration, within the per-video limit, language match, and topic relevance with at least 60% term coverage. It then fills greedily.
- If the total is below 90% of the target, `unmet_constraints` reports the shortfall instead of breaking a limit (SRS 5.5 business rule).
- Unit tests cover never exceeding the total, independence from popularity, and fill order ([[TQ-1]]).
- Creation is idempotent: a retry resumes into the same playlist ([[NFR-4]]).

## Related requirements

[[FR-5]] [[NFR-4]] [[TQ-1]]

## Sources

- https://en.wikipedia.org/wiki/Knapsack_problem
