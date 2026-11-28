# Changelog

All notable changes to this project. Format: [Keep a Changelog](https://keepachangelog.com/),
versioning: [SemVer](https://semver.org/). Stage tags: `v0.1.0-stage1`, `v0.2.0-stage2`,
`v0.3.0-stage3`, `v1.0.0`.

## [Unreleased]

### Added

- Structured MCP output schemas for all nine tools. The local-check skill now builds both the source distribution and wheel.
- Second-brain notes covering Windows live setup, playlist recovery, live acceptance, and OAuth sign-out.

### Changed

- Quota preflight reserves both quota buckets and credits known cache hits. Each dispatched API attempt is charged, and fully cached public workflows can complete after quota exhaustion.
- Recommendations and engagement analysis report failed playlist reads and sampling limits.
- Expired cache entries are purged during server operation and at startup. Windows OAuth tokens use user-bound DPAPI protection with an owner-only ACL.

### Fixed

- Playlist proposals show every positive duration shortfall and respect explicit language variants.
- Malformed video URLs return a validation error before any provider call. Unicode and percent-encoded channel handles are supported.
- Playlist writes record attempts durably, bind retries to the original provider mode and channel, and reconcile uncertain results before resuming.

### Security

- Public video tools reject private metadata. Shared video caches keep only explicitly public entries and remove older non-public entries. Authorised personal reads and searches derived from account signals bypass the shared cache.
- Exception tracebacks receive secret redaction. Git ignores SQLite sidecars and local audit folders, and both built distributions were checked for credential files and scratch artifacts.

### Verification

- 243 offline tests and 18 automated skill evaluations passed. The installed wheel served a replay request over stdio, and the vault validator passed 53 notes and ADR citations.
- The public live smoke suite passed. A later OAuth run verified discovery, recommendations, engagement analysis, confirmation-gated private playlist creation, and a retry with the same playlist ID. Google confirmed revocation, and the local token was removed.
- Gitleaks found no credentials in local Git history. The working-tree audit found no confirmed credentials. See the [live acceptance note](brain/projects/yt-mcp/live-acceptance.md) for the live test record.

### Earlier unreleased entries

### Added
- `scripts/demo.py`, `scripts/oauth_login.py`, `scripts/run_full_demo.sh` for the live end-to-end demo.
- `min_video_seconds` playlist filter (default 60 s) and `~/.yt-mcp/env` loading (no secrets in MCP client configs).
### Fixed
- DEF-005 links in real video descriptions polluted similarity terms (found in first live run).

## [0.4.0] - 2026-11-25
### Added
- MCP server over stdio with 9 tools (`get_video_details`, `find_similar_videos`,
  `find_similar_channels`, `recommend_videos`, `analyze_engagement`, `propose_playlist`,
  `create_playlist`, `auth_start`, `get_server_status`) and skill resources
  `skill://video-to-playlist`, `skill://local-check`.
- Provider interface with live (YouTube Data API v3, 10 s timeout, 2 retries) and replay
  (synthetic fixtures) implementations; SQLite cache with per-kind TTL (max 30 days).
- Two-bucket quota ledger with pre-flight rejection before any API call.
- Google OAuth (loopback + PKCE), minimal scopes, 0600 token storage, refresh, revoke.
- Local TF-IDF/cosine similarity for videos and channels; recommendations and engagement
  analysis from likes/subscriptions/playlists.
- Constraint-based playlist proposal and confirmation-gated, idempotent creation.
- Agent Skills: video-to-playlist, local-check, brain-ingest, brain-refine, brain-query, with evaluations.
- Obsidian second brain (PARA) with 14 research notes, requirement notes, areas and session log.
- 211 tests (unit, integration, end-to-end, negative, over-budget, security), CI workflows,
  scheduled live tests, validators, secret scanning.
- Design documentation (UML, ER, sequence, state), ADR-0001 ... ADR-0007, development plan,
  traceability matrix, test plan/results, defect log, stage reviews.

### Fixed
- DEF-001 channel similarity query dropped title words.
- DEF-002 playlist relevance accepted off-topic videos.
- DEF-003 invalid fixture video ID.
- DEF-004 brain-query hyphen tokenisation.
