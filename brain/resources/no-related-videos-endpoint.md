---
title: No related-videos endpoint
type: research
status: distilled
created: 2026-11-25
updated: 2026-11-25
authors: [Kabir Ahuja]
tags: [youtube-api, similarity]
requirements: [FR-1, FR-2]
sources: [https://developers.google.com/youtube/v3/revision_history, https://developers.google.com/youtube/v3/docs/search/list]
ai_assisted: true
---
# No related-videos endpoint

## Key points

- The `relatedToVideoId` parameter of `search.list` was **deprecated in August 2023** (see the API revision history). There is no supported endpoint that returns "related videos".
- There is also no related-channels endpoint.
- `search.list` with `q=<keywords>` and `type=video|channel` is the official way to find candidates; it returns IDs and snippets, so details (duration, tags, category) need a follow-up `videos.list` call.
- Search results can include videos that later turn out to be private, deleted or upcoming live streams.

## Implications for YT-MCP

- Similarity is computed **locally**: build a query from the source's title and tags, fetch candidates, then rank with TF-IDF and cosine similarity plus weighted category, duration and tag scores ([[tfidf-cosine-similarity]], [[FR-1]], [[FR-2]]).
- Exclude the source, duplicates and unavailable results after `videos.list` ([[FR-1]] 1.2).
- Scores must be labelled as application-computed (SRS 5.5).

## Related requirements

[[FR-1]] [[FR-2]]

## Sources

- https://developers.google.com/youtube/v3/revision_history
- https://developers.google.com/youtube/v3/docs/search/list
