# Changelog

All notable changes to this project. Format: [Keep a Changelog](https://keepachangelog.com/),
versioning: [SemVer](https://semver.org/). Stage tags: `v0.1.0-stage1`, `v0.2.0-stage2`,
`v0.3.0-stage3`, `v1.0.0`.

## [Unreleased]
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
