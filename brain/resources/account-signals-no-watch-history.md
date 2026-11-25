---
title: Account signals without watch history
type: research
status: distilled
created: 2026-11-25
updated: 2026-11-25
authors: [Kabir Ahuja]
tags: [youtube-api, personalisation]
requirements: [FR-3, FR-4]
sources: [https://developers.google.com/youtube/v3/docs/videos/list#myRating, https://developers.google.com/youtube/v3/docs/subscriptions/list, https://developers.google.com/youtube/v3/revision_history]
ai_assisted: true
---
# Account signals without watch history

## Key points

- The API **does not expose watch history or watch time**. The `watchHistory` and `watchLater` related playlists stopped being available to API clients around 2016.
- Available personal signals with `youtube.readonly`:
  - liked videos via `videos.list(myRating=like)`, which returns full video resources;
  - subscriptions via `subscriptions.list(mine=true)`, where `snippet.publishedAt` is when the user subscribed;
  - own playlists via `playlists.list(mine=true)` plus `playlistItems.list`, where `snippet.publishedAt` is when the item was added.
- `videos.list(myRating=like)` gives **no timestamp for the like itself**, so likes cannot be trended over time.
- Any source can be empty, private or inaccessible for a given account.

## Implications for YT-MCP

- FR-3 builds an interest profile from likes and playlist videos (TF-IDF centroid) plus subscribed channels ([[FR-3]]).
- FR-4 trends use subscription dates and playlist-addition dates; likes are explicitly "not trended" ([[FR-4]]).
- Every output carries the notice "not watch history". Each source is reported as ok, empty or unavailable, and a no-data response is returned when nothing is usable.

## Related requirements

[[FR-3]] [[FR-4]]

## Sources

- https://developers.google.com/youtube/v3/docs/videos/list#myRating
- https://developers.google.com/youtube/v3/docs/subscriptions/list
- https://developers.google.com/youtube/v3/revision_history
