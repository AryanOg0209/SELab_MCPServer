---
title: ISO 8601 durations
type: research
status: distilled
created: 2026-11-25
updated: 2026-11-25
authors: [Naman Jindal]
tags: [youtube-api, durations]
requirements: [FR-5, TQ-1]
sources: [https://developers.google.com/youtube/v3/docs/videos#contentDetails.duration, https://en.wikipedia.org/wiki/ISO_8601#Durations]
ai_assisted: true
---
# ISO 8601 durations

## Key points

- `videos.list(part=contentDetails)` returns `duration` as an ISO 8601 duration: `PT#H#M#S`, e.g. `PT1H5M30S` = 3930 s.
- Videos of 24 hours or more include days: `P1DT2H` (`P#DT#H#M#S`). Weeks (`P#W`) are allowed by the standard.
- Upcoming live broadcasts report `P0D`, which means no usable duration.
- Missing components are simply omitted (`PT45S`, `PT2H`).

## Implications for YT-MCP

- `durations.parse_iso8601_duration` uses one regex covering W/D/H/M/S, returns seconds or `None`, and is unit-tested with edge cases ([[FR-5]] 5.7, [[TQ-1]]).
- Videos with no duration (live, upcoming, `P0D`) are excluded from playlists, with an explicit "excluded" reason.
- All duration constraints compare seconds; minutes are shown rounded to 2 decimals.

## Related requirements

[[FR-5]] [[TQ-1]]

## Sources

- https://developers.google.com/youtube/v3/docs/videos#contentDetails.duration
- https://en.wikipedia.org/wiki/ISO_8601#Durations
