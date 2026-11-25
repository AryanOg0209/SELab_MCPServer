---
title: YouTube API error reasons
type: research
status: distilled
created: 2026-11-25
updated: 2026-11-25
authors: [Aryan Malik]
tags: [youtube-api, errors]
requirements: [FR-8, TQ-4, NFR-1, FR-6]
sources: [https://developers.google.com/youtube/v3/docs/errors]
ai_assisted: true
---
# YouTube API error reasons

## Key points

- Errors come as `{"error": {"code": <http>, "errors": [{"reason": "..."}]}}`; the **reason** is the reliable discriminator.
- `quotaExceeded` (403): the daily quota is used up. Retrying will not help until the reset.
- `rateLimitExceeded` / `userRateLimitExceeded` (403) or HTTP 429: too many requests. These are transient, so back off and retry.
- `youtubeSignupRequired`: the Google account has **no YouTube channel** and cannot own playlists. The docs list it under 401, so match on the reason, not the status.
- `insufficientPermissions` (403): the token lacks the needed scope.
- 401 `authError`: the access token is expired or invalid; refresh it.
- `videoNotFound` / `playlistNotFound` (404).
- 5xx `backendError`: transient.

## Implications for YT-MCP

- `provider/errors.py` maps reasons to stable codes: `QUOTA_EXCEEDED`, `RATE_LIMITED`, `NO_CHANNEL`, `INSUFFICIENT_SCOPE`, `AUTH_EXPIRED`, `NOT_FOUND`, `API_UNAVAILABLE` ([[FR-8]]).
- Only transient errors are retried, at most twice ([[NFR-1]]). `quotaExceeded` marks the ledger as exhausted for the day.
- Each mapping has a negative test ([[TQ-4]]).

## Related requirements

[[FR-8]] [[TQ-4]] [[NFR-1]] [[FR-6]]

## Sources

- https://developers.google.com/youtube/v3/docs/errors
