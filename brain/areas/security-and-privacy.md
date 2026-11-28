---
title: Security and privacy
type: area
status: active
created: 2026-11-25
updated: 2026-11-28
authors: [Naman Jindal]
tags: [area, security, privacy]
requirements: [NFR-3, NFR-5, NFR-6, NFR-7]
---

# Security and privacy (ongoing responsibility)

Evidence: [[prompt-injection-untrusted-metadata]], [[oauth-installed-app-pkce]],
[[youtube-developer-policies-caching]].

## Controls in place

| Threat | Control | Test |
|---|---|---|
| Hostile title triggers a write ([[NFR-6]]) | strict boolean `confirmed`, stored proposal + SHA-256 hash, expiry | `tests/security/test_security.py::test_hostile_titles_cannot_bypass_confirmation` |
| Token leakage ([[NFR-5]]) | POSIX mode 0600 or Windows user-bound DPAPI with an owner-only ACL, outside the repo and with log redaction | `test_token_never_in_tool_output_or_logs`, `test_log_redaction` |
| Secrets committed | `.gitignore`, `scripts/scan_secrets.py`, gitleaks in CI | `test_repository_contains_no_secrets` |
| Over-broad scopes | `youtube.readonly` by default, `youtube` only for writes (ADR-002) | `test_minimum_oauth_scopes` |
| Personal data retention ([[NFR-7]]) | personal data never cached; tokens deleted on revoke/`invalid_grant`; cache expiry enforced on access, during runtime and at startup | `test_personal_data_is_not_cached`, `test_refresh_invalid_grant_deletes_token_7_day_expiry` |
| Unauthorised write path ([[NFR-3]]) | only `create_playlist` calls insert methods | `test_only_create_playlist_reaches_write_methods` |

## Team rules

- Never paste API keys, client secrets or tokens into chats, AI tools, issues or notes.
- Real account data never goes into fixtures; fixtures are synthetic (`scripts/make_fixtures.py`).

## Live test sessions

Obtain fresh consent from the channel owner for each live test session.
Revoke the Google grant at session end, including when a check fails.
Confirm that the local token file is absent and the server is unauthorised.
Record test outcomes without account identifiers, private playlist URLs,
consent links, keys, tokens, or personal signals. See [[live-acceptance]] and
[[youtube-live-setup-windows]].
