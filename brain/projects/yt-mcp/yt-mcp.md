---
title: YT-MCP project hub
type: project
status: active
created: 2026-11-25
updated: 2026-11-25
authors: [Kabir Ahuja, Aryan Malik, Naman Jindal]
tags: [project, hub]
---

# YT-MCP project hub

YouTube Video Intelligence MCP Server - Software Engineering course, IIIT Bangalore.
Team: Kabir Ahuja (BT2024004), Aryan Malik (BT2024006), Naman Jindal (BT2024203).

## Goal

A local stdio MCP server that helps an AI client find similar videos and channels,
recommend from the user's own likes/subscriptions/playlists, analyse those signals and
create constraint-based playlists **only after explicit confirmation**, using the official
YouTube Data API v3 only.

## Map

- Requirements: [[requirements-map]] (one note per FR/NFR/TQ/SK, e.g. [[FR-5]])
- Areas: [[quota-management]], [[security-and-privacy]]
- Key research: [[no-related-videos-endpoint]], [[tfidf-cosine-similarity]],
  [[youtube-api-quota]], [[oauth-installed-app-pkce]], [[prompt-injection-untrusted-metadata]]
- Decisions: `docs/adr/` (ADR-001 ... ADR-007), each citing notes in this vault
- Plan: `docs/development-plan.md`; traceability: `docs/traceability.md`
- AI sessions: [[2026-11-25-claude-code-bootstrap]]

## Stage status

| Stage | Deliverables | Status |
|---|---|---|
| 1 Requirements | SRS v1.4, vault + index/log, >= 10 ingested notes, AGENTS.md, repo + CI skeleton | done (SRS submitted 9 Nov) |
| 2 Design | architecture + UML/ER, ADRs, brain-refine, brain-query, first local-check | drafted - needs team review |
| 3 Testing & CI | test plan + results, video-to-playlist skill + evals, defect log, reviews | drafted - needs team review |
| 4 Review | live demo FR-1..FR-5, skills live, note -> ADR -> code -> test walkthrough, release tag | pending |
