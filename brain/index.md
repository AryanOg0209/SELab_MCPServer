---
title: YT-MCP second brain - index
type: index
status: active
created: 2026-11-25
updated: 2026-11-28
tags: [index]
---

# YT-MCP second brain

Entry point of the team's Obsidian vault (SRS 6.2). Open the `brain/` folder as a vault in
Obsidian. Every run of a brain skill is recorded in [[log]].

## How the vault is organised (PARA)

| Folder | Holds |
|---|---|
| `inbox/` | New notes from **brain-ingest**, waiting for review |
| `projects/yt-mcp/` | Delivery-specific notes: [[yt-mcp]] hub, [[requirements-map]], requirement notes (FR/NFR/TQ/SK), AI session records |
| `areas/` | Ongoing responsibilities: [[quota-management]], [[security-and-privacy]] |
| `resources/` | Distilled reference knowledge (API facts, algorithms, protocols) |
| `archive/` | Notes no longer relevant |

## Workflow

1. **brain-ingest** (`skills/brain-ingest`) - capture a source into `inbox/`.
2. Review in a PR, then **brain-refine** (`skills/brain-refine`) - move to PARA, mark
   `status: distilled`, merge duplicates, fix links, regenerate this index.
3. **brain-query** (`skills/brain-query`) - answer questions and draft ADRs with citations.
4. ADRs in `docs/adr/` cite distilled notes; the traceability matrix
   (`docs/traceability.md`) links requirement -> issue -> PR -> test -> skill -> note.

## Notes

<!-- index:start -->
### inbox/ (0)

- (empty)

### projects/ (5)

- [[live-acceptance]] - Live YouTube acceptance
- [[playlist-write-recovery]] - Playlist write recovery
- [[requirements-map]] - Requirements map
- [[2026-11-25-claude-code-bootstrap]] - AI session - Claude Code bootstrap of implementation, tests, skills and docs
- [[yt-mcp]] - YT-MCP project hub

### areas/ (2)

- [[quota-management]] - Quota management
- [[security-and-privacy]] - Security and privacy

### resources/ (15)

- [[account-signals-no-watch-history]] - Account signals without watch history
- [[agent-skills-format]] - Agent Skills format
- [[iso8601-durations]] - ISO 8601 durations
- [[mcp-stdio-tools-resources]] - MCP stdio, tools and resources
- [[no-related-videos-endpoint]] - No related-videos endpoint
- [[oauth-installed-app-pkce]] - OAuth for installed apps with PKCE
- [[oauth-testing-mode-7-day-expiry]] - OAuth Testing mode 7-day refresh token expiry
- [[playlist-selection-greedy-knapsack]] - Playlist selection with a greedy fill under constraints
- [[prompt-injection-untrusted-metadata]] - Prompt injection through untrusted metadata
- [[python-mcp-sdk-v2]] - Python MCP SDK v2
- [[tfidf-cosine-similarity]] - TF-IDF and cosine similarity
- [[youtube-api-error-reasons]] - YouTube API error reasons
- [[youtube-api-quota]] - YouTube API quota
- [[youtube-developer-policies-caching]] - YouTube developer policies on caching and user data
- [[youtube-live-setup-windows]] - YouTube live setup on Windows

### archive/ (0)

- (empty)
<!-- index:end -->
