---
title: Requirements map
type: project
status: active
created: 2026-11-25
updated: 2026-11-25
tags: [requirements, traceability]
---

# Requirements map

One note per SRS v1.4 requirement. The full requirement -> issue -> PR -> test -> skill ->
note matrix is `docs/traceability.md`.

| Functional | Non-functional | Tests | Skills |
|---|---|---|---|
| [[FR-1]] similar videos | [[NFR-1]] timeouts/retries | [[TQ-1]] unit | [[SK-1]] video-to-playlist |
| [[FR-2]] similar channels | [[NFR-2]] batching/caching | [[TQ-2]] integration | [[SK-2]] local-check |
| [[FR-3]] recommendations | [[NFR-3]] no write w/o confirmation | [[TQ-3]] end-to-end | [[SK-3]] brain-ingest |
| [[FR-4]] analysis | [[NFR-4]] partial success | [[TQ-4]] negative | [[SK-4]] brain-refine |
| [[FR-5]] playlists | [[NFR-5]] scopes/secrets | [[TQ-5]] fixtures in CI | [[SK-5]] brain-query |
| [[FR-6]] OAuth/channel | [[NFR-6]] untrusted text | [[TQ-6]] over-budget | |
| [[FR-7]] provider/quota/cache | [[NFR-7]] personal data | [[TQ-7]] skill evals | |
| [[FR-8]] validation | [[NFR-8]] official API only | [[TQ-8]] regressions | |
