---
title: YouTube API quota
type: research
status: distilled
created: 2026-11-25
updated: 2026-11-25
authors: [Aryan Malik]
tags: [youtube-api, quota]
requirements: [FR-7, NFR-2, NFR-8, TQ-5, TQ-6]
sources: [https://developers.google.com/youtube/v3/determine_quota_cost, https://developers.google.com/youtube/v3/getting-started#quota]
ai_assisted: true
---
# YouTube API quota

## Key points

- Every Google Cloud project gets a default daily quota of **10,000 units** for the YouTube Data API v3.
- Most read (`list`) methods cost **1 unit** per request, regardless of how many items are returned (up to `maxResults=50`).
- Write methods are expensive: `playlists.insert` and `playlistItems.insert` cost **50 units each**.
- `search.list` is treated specially. Historically it cost 100 units from the shared pool; the project statement and our SRS (2.5, 3.3) describe a **separate default bucket of 100 `search.list` calls per day**. The actual project quota must be checked in the Google Cloud console.
- Quota resets daily at **midnight Pacific Time**.
- Requests that fail still cost quota (at least 1 unit for invalid requests).
- Extra quota requires an audit; creating extra Cloud projects to gain quota is not allowed (NFR-8).

## Implications for YT-MCP

- Costs live in configuration (`config.DEFAULT_COSTS`), with search tracked in its own bucket, so the numbers can be corrected without code changes ([[FR-7]]).
- Each workflow builds a worst-case plan and is rejected **before** any API call if it does not fit ([[TQ-6]]); see [[quota-management]].
- Batch `videos.list` by 50 IDs and cache public metadata ([[NFR-2]]).
- Creating a playlist with N videos costs `50 + 50N` units: a 10-video playlist uses 550 units, about 5% of the daily pool.
- CI must never hit the live API; scheduled live tests have a fixed budget ([[TQ-5]]).

## Open questions

- Confirm the search bucket size and whether search also consumes pool units in our Cloud project (setting `YT_MCP_COST_SEARCH_UNITS`).

## Related requirements

[[FR-7]] [[NFR-2]] [[NFR-8]] [[TQ-5]] [[TQ-6]]

## Sources

- https://developers.google.com/youtube/v3/determine_quota_cost
- https://developers.google.com/youtube/v3/getting-started#quota
