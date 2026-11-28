---
title: OAuth for installed apps with PKCE
type: research
status: distilled
created: 2026-11-25
updated: 2026-11-28
authors: [Aryan Malik]
tags: [oauth, security]
requirements: [FR-6, FR-3, NFR-5]
sources: [https://developers.google.com/identity/protocols/oauth2/native-app, https://datatracker.ietf.org/doc/html/rfc7636, https://developers.google.com/youtube/v3/guides/auth/installed-apps]
ai_assisted: true
---
# OAuth for installed apps with PKCE

## Key points

- For desktop/CLI ("installed") apps, Google recommends the **loopback IP redirect** (`http://127.0.0.1:<port>`); the old out-of-band copy/paste flow was deprecated in 2022.
- **PKCE** (RFC 7636): the app sends `code_challenge = BASE64URL(SHA256(code_verifier))` with `code_challenge_method=S256`, and later proves possession with the verifier during the code exchange.
- A random `state` parameter protects against CSRF and must be checked on the redirect.
- `access_type=offline` returns a refresh token. `include_granted_scopes=true` enables incremental authorisation (ask for write scope only when needed).
- YouTube scopes: `youtube.readonly` (read account data), `youtube` (manage account, including playlists), `youtube.force-ssl` (like `youtube`, and also covers some operations such as comments).
- Access tokens last about 1 hour; refresh tokens can be revoked by the user at any time.

## Implications for YT-MCP

- `auth/oauth.py`: one-shot loopback listener, PKCE S256, `state` check, token exchange ([[FR-6]]).
- Request only `youtube.readonly` by default, adding `youtube` only for playlist creation (ADR-002, [[NFR-5]]).
- Tokens are stored in `~/.yt-mcp/oauth_token.json` with POSIX mode 0600 or Windows user-bound DPAPI and an owner-only ACL. Windows migrates legacy plaintext tokens on load. Tokens stay out of the repo, logs and tool output; see [[security-and-privacy]].

## Related requirements

[[FR-6]] [[FR-3]] [[NFR-5]]

## Sources

- https://developers.google.com/identity/protocols/oauth2/native-app
- https://datatracker.ietf.org/doc/html/rfc7636
- https://developers.google.com/youtube/v3/guides/auth/installed-apps
