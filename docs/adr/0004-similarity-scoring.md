# ADR-0004: Similarity scoring formula, weights and thresholds

- **Status:** Proposed (implemented and tuned on fixtures in v0.4.0)
- **Date:** 2026-11-25
- **Deciders:** Kabir Ahuja, Aryan Malik, Naman Jindal
- **Requirements:** FR-1.3, FR-2.2, FR-2.3, FR-3.2, FR-5.2, FR-5.8, Appendix C (weights/thresholds)

## Context

The API offers no related-videos/channels endpoint ([[no-related-videos-endpoint]]), so
ranking is local. The SRS fixes the technique (TF-IDF, cosine, weighted category/duration/tags)
but not the weights ([[tfidf-cosine-similarity]]).

## Decision

**Videos (FR-1):** `score = sum(w_f * s_f) / sum(w_f)` over available features.

| Feature | Signal | Weight |
|---|---|---|
| text | TF-IDF cosine of title (x2) + description + tags | 0.55 |
| tags | Jaccard of lower-cased tags (skipped if either has none) | 0.20 |
| category | 1 if same `categoryId` | 0.15 |
| duration | min/max duration ratio | 0.10 |

**Channels (FR-2):** text 0.70 (description + keywords x2 + 10 recent upload titles),
topic-category Jaccard 0.20, audience size 0.10 (log-scale; skipped when hidden).

**Recommendations (FR-3):** 0.75 cosine to the interest-profile centroid + 0.15 subscribed
channel + 0.10 frequently-liked category.

**Playlist relevance (FR-5):** TF-IDF cosine to the topic >= 0.05 **and** >= 60% of topic
terms present in the video (added after DEF-002). Never views/likes (FR-5.8).

**Playlist quality filter (added after the first live run):** videos shorter than
`min_video_seconds` (default 60 s, `YT_MCP_MIN_VIDEO_SECONDS`, 0 disables) are excluded and
reported as `shorter_than_60_s`. Live searches return many Shorts, which met every SRS
constraint but made playlists of 13-second clips; the exclusion is objective metadata
(duration) and always visible in `excluded_candidates`, so FR-5.3/FR-5.8 still hold.

Minimum similarity to be listed: 0.05. All weights are configuration (`config.py`).

## Tuning on fixtures

Weights were checked against the synthetic fixture corpus: for `pyDecorat01` the top results
are other Python function/closure videos; for `@pythontutorhub` the top channel is
CodeCraft Academy / Data Dojo, not cooking or guitar; missing tags and hidden statistics
reduce the feature set but never fail. These expectations are encoded in
`tests/e2e/test_tools_e2e.py` and `tests/unit/test_regressions.py`.

## Consequences

- Text dominates because titles/descriptions are always present; tags are often missing.
- Renormalisation means a video without tags is not penalised to zero.
- Scores are labelled "application-computed, not a YouTube metric" (SRS 5.5).

## Evidence

- [[tfidf-cosine-similarity]] - formulas and explanation terms
- [[no-related-videos-endpoint]] - why local ranking is required
- [[playlist-selection-greedy-knapsack]] - why relevance, not popularity, drives selection
