---
title: OAuth Testing mode 7-day refresh token expiry
type: research
status: distilled
created: 2026-11-25
updated: 2026-11-25
authors: [Aryan Malik]
tags: [oauth]
requirements: [FR-6]
sources: [https://developers.google.com/identity/protocols/oauth2#expiration]
ai_assisted: true
---
# OAuth Testing mode 7-day refresh token expiry

## Key points

- A Google Cloud project whose OAuth consent screen uses the **External** user type with publishing status **Testing** gets refresh tokens that **expire after 7 days**.
- Testing mode also limits the app to listed test users (up to 100).
- An expired or revoked refresh token makes the token endpoint answer `invalid_grant`.
- Publishing to Production (with verification for sensitive scopes) removes the 7-day limit. For a course project we stay in Testing.

## Implications for YT-MCP

- On `invalid_grant` the server **deletes the stored token** ([[NFR-7]]) and returns `AUTH_EXPIRED` with guidance: call `auth_start` again, since weekly re-authorisation is expected ([[FR-6]]).
- The demo checklist must include re-authorising within 7 days of the live demonstration.
- Integration test: `test_refresh_invalid_grant_deletes_token_7_day_expiry`.

## Sources

- https://developers.google.com/identity/protocols/oauth2#expiration
