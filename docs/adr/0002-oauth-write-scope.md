# ADR-0002: OAuth scopes - `youtube.readonly` by default, `youtube` for playlist writes

- **Status:** Proposed (implemented in v0.4.0)
- **Date:** 2026-11-25
- **Deciders:** Kabir Ahuja, Aryan Malik, Naman Jindal
- **Requirements:** FR-5.5, FR-6.1, NFR-5, security testing (minimum scopes)

## Context

NFR-5 requires requesting only the scopes needed. Reads of likes/subscriptions/playlists
need `youtube.readonly`. `playlists.insert` and `playlistItems.insert` accept either
`https://www.googleapis.com/auth/youtube` or `.../youtube.force-ssl`
([[oauth-installed-app-pkce]]).

## Options considered

1. **`youtube.force-ssl` for everything** - one consent; but grants more than needed
   (it also authorises operations such as comment management) and asks for write access
   even for read-only users.
2. **`youtube` for everything** - narrower than force-ssl, but still write access for users
   who only want recommendations.
3. **Incremental: `youtube.readonly` first, add `youtube` only when the user wants to create
   a playlist** (`auth_start(scopes="read_write")`, `include_granted_scopes=true`).

## Decision

Option 3. `auth_start(scopes="read")` requests only `youtube.readonly`;
`auth_start(scopes="read_write")` adds `youtube` (not `youtube.force-ssl`). The server checks
granted scopes before each personal read (FR-3/FR-4) and before any write (FR-5) and returns
`INSUFFICIENT_SCOPE` with the exact next action.

## Consequences

- Users who never create playlists never grant write access.
- A second consent screen appears the first time a playlist is created.
- Test: `tests/security/test_security.py::test_minimum_oauth_scopes`,
  `tests/e2e/test_negative.py::test_not_signed_in_and_readonly_scope`.
- Re-authorisation every 7 days in Testing mode applies to both scopes
  ([[oauth-testing-mode-7-day-expiry]]).

## Evidence

- [[oauth-installed-app-pkce]] - scope meanings, incremental authorisation, PKCE
- [[oauth-testing-mode-7-day-expiry]] - refresh-token lifetime in Testing mode
