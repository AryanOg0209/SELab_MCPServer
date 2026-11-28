---
title: Live YouTube acceptance
type: project
status: active
created: 2026-11-28
updated: 2026-11-28
tags: [testing, youtube, oauth, playlist]
requirements: [FR-1, FR-2, FR-3, FR-4, FR-5, FR-6, TQ-5]
ai_assisted: true
---

# Live YouTube acceptance

## Manual run on Windows (2026-11-28)

| Check | Observed result |
|---|---|
| Public discovery (FR-1, FR-2) | Video lookup and similar-video and channel tools passed using live YouTube responses. |
| Personal reads (FR-3, FR-4) | Recommendations and engagement analysis both succeeded under OAuth. |
| Preview and confirmation (FR-5) | The preview was private. Calling create without confirmation returned CONFIRMATION_REQUIRED. |
| Confirmed write and retry (FR-5) | One private playlist was created with three items. Retrying the same approved proposal returned the original playlist ID. |
| Sign-out (FR-6) | Google confirmed revocation. The local token file was absent and the server reported unauthorised. |

The earlier API-key smoke run passed three tests. This later manual run used
OAuth through the MCP tool interface on the current working tree. The
scheduled GitHub run and the Stage 4 client evaluation are separate evidence.
The successful retry checks completed-write idempotency. See
[[playlist-write-recovery]] for the automated lost-response cases.

Release summary: [project changelog](../../../CHANGELOG.md). Reproduction:
[[youtube-live-setup-windows]]. Session practice: [[security-and-privacy]].
