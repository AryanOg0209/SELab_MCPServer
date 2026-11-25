---
title: YouTube developer policies on caching and user data
type: research
status: distilled
created: 2026-11-25
updated: 2026-11-25
authors: [Aryan Malik]
tags: [policy, privacy]
requirements: [NFR-7, FR-7, NFR-8]
sources: [https://developers.google.com/youtube/terms/developer-policies]
ai_assisted: true
---
# YouTube developer policies on caching and user data

## Key points

- API clients may store (cache) API data only for a limited time. The policies cap stored data at **30 calendar days**, after which it must be refreshed or deleted.
- When a user revokes access, data obtained through that authorisation (including tokens) must be deleted.
- Personal data may be used only for the purpose the user authorised.
- Policies also restrict deriving new metrics from API data. Our SRS Appendix C notes the analysis/scoring presentation must be re-checked against current policy before any use beyond the course demo.
- No scraping and no unofficial endpoints; use only the official API.

## Implications for YT-MCP

- Cache TTLs are per resource kind and **clamped to 30 days**; expired rows are purged at start-up ([[NFR-7]], ADR-003).
- Personal data (likes, subscriptions, own playlists) is **never cached**, only held in memory per request.
- `auth_start(revoke=true)` and `invalid_grant` both delete stored tokens.
- Scores are labelled "application-computed, not a YouTube metric" (SRS 5.5).

## Related requirements

[[NFR-7]] [[FR-7]] [[NFR-8]]

## Sources

- https://developers.google.com/youtube/terms/developer-policies
