# GitHub issue drafts

One issue per requirement group. Acceptance criteria come from SRS v1.4. Create them in this
order on the empty repository so the numbers match `docs/traceability.md`; a `gh` script is
at the end.

| # | Title | Labels | Requirements |
|---|---|---|---|
| 1 | Repository skeleton, CI, AGENTS.md | process, stage-1 | SRS 6.2, 6.3 |
| 2 | Second brain vault with 10+ research notes | brain, stage-1 | SK-3, SRS 6.2 |
| 3 | Provider interface, replay fixtures and caching | backend | FR-7.1, FR-7.3, FR-7.4, NFR-1, NFR-2 |
| 4 | Quota ledger and pre-flight rejection | backend | FR-7.2, TQ-6 |
| 5 | Input validation and error envelopes | backend | FR-8.1, SRS 3.1, 3.4, NFR-6 |
| 6 | FR-1 similar videos | feature | FR-1.1-1.3 |
| 7 | FR-2 similar channels | feature | FR-2.1-2.3 |
| 8 | OAuth sign-in, scopes, re-authorisation, no-channel | security | FR-6.1, FR-6.2, NFR-5, NFR-7 |
| 9 | FR-3 personalised recommendations | feature | FR-3.1-3.3 |
| 10 | FR-4 engagement analysis | feature | FR-4.1-4.3 |
| 11 | FR-5 propose_playlist solver and preview | feature | FR-5.1-5.3, 5.7, 5.8 |
| 12 | FR-5 create_playlist confirmation gate and idempotency | feature, security | FR-5.4-5.6, NFR-3, NFR-4 |
| 13 | Live YouTube provider with timeouts and retries | backend | FR-7.1, NFR-1, NFR-8 |
| 14 | MCP adapter: 9 tools, skill resources, server status | backend | SRS 3.3, FR-7.3 |
| 15 | video-to-playlist skill with evaluations | skill, stage-3 | SK-1, TQ-7 |
| 16 | local-check skill | skill, stage-2 | SK-2 |
| 17 | brain-refine and brain-query skills | skill, brain, stage-2 | SK-4, SK-5 |
| 18 | Security test suite | test, security | SRS 5.4 security testing |
| 19 | Scheduled live tests with a fixed budget | test, ci | TQ-5 |
| 20 | Architecture/design docs (UML, ER) and ADRs | docs, stage-2 | SRS 6.2, Appendix C |
| 21 | Test plan, results, defect log, stage reviews | docs, stage-3 | TQ-1..TQ-8, SRS 6.2 |
| 22 | Stage 4 demo and final release | release, stage-4 | SRS 6.3 |

---

### #1 Repository skeleton, CI, AGENTS.md
- [ ] `pyproject.toml`, `src/` layout, `tests/`, `fixtures/`, `skills/`, `brain/`, `docs/adr/`
- [ ] CI on every PR: build, lint, tests, secret scanning, SKILL.md validation, brain-note validation (SRS 6.2)
- [ ] `AGENTS.md`, README, CONTRIBUTING with the branching strategy

### #2 Second brain vault with 10+ research notes
- [ ] Obsidian vault `brain/` with `inbox/ projects/ areas/ resources/ archive/ index.md log.md`
- [ ] At least 10 research notes added via brain-ingest, with runs recorded in `log.md`
- [ ] Notes use `[[wikilinks]]` to requirement IDs

### #3 Provider interface, replay fixtures and caching
- [ ] All YouTube operations go through a provider interface with live and fixture implementations (FR-7.1)
- [ ] Reasonable caching/batching for permitted metadata (FR-7.3); cached data deleted after at most 30 days (NFR-7)
- [ ] Repeated development runs do not consume daily quota (FR-7.4); tools answer from cache/fixtures without network (NFR-1)

### #4 Quota ledger and pre-flight rejection
- [ ] Track quota per request (FR-7.2); 10,000 units + 100 search calls/day; costs held in configuration (SRS 3.3)
- [ ] Reject a planned workflow before calling the API if it would exceed the remaining budget (FR-7.2)
- [ ] Tests prove over-budget workflows make no API call (TQ-6)

### #5 Input validation and error envelopes
- [ ] Validate tool inputs; understandable errors for bad references, private/deleted videos, missing data, authorisation failures, quota exhaustion and rate limiting (FR-8.1)
- [ ] Error responses include a short message and a suggested next action (SRS 3.1)
- [ ] Diagnostics never interrupt the stdio stream (SRS 3.4)

### #6 FR-1 similar videos
- [ ] Accept a valid video URL or ID; useful validation error for invalid references (FR-1.1)
- [ ] Retrieve source metadata, search public candidates, exclude duplicates, the source and unavailable results (FR-1.2)
- [ ] Local TF-IDF + cosine + weighted category/duration/tags; show why similar; missing tags do not fail (FR-1.3)

### #7 FR-2 similar channels
- [ ] Accept channel URLs, IDs and handles; report unresolvable references (FR-2.1)
- [ ] Compare descriptions and recent-video metadata with TF-IDF/cosine/weighted scoring (FR-2.2)
- [ ] Ranked list with brief reasons; works when statistics are hidden (FR-2.3)

### #8 OAuth sign-in, scopes, re-authorisation, no-channel
- [ ] Google OAuth sign-in, scope checks, re-authorisation guidance on expiry/revocation, including the 7-day Testing-mode refresh-token expiry (FR-6.1)
- [ ] Handle accounts without a YouTube channel at playlist creation (FR-6.2)
- [ ] Only required scopes; tokens protected and never in repo/logs/output (NFR-5); tokens deleted on revocation (NFR-7)

### #9 FR-3 personalised recommendations
- [ ] Require OAuth to read likes, subscriptions and playlists; no watch history (FR-3.1)
- [ ] Recommend accessible videos with short explanations (FR-3.2)
- [ ] Report an inaccessible source and use the rest; informative no-data response (FR-3.3)

### #10 FR-4 engagement analysis
- [ ] Top channels, categories and duration preferences (FR-4.1)
- [ ] Trends and period comparisons from likes/subscriptions/playlist additions, never presented as watch history (FR-4.2)
- [ ] Label missing data; distinguish app-computed from YouTube-reported (FR-4.3)

### #11 FR-5 propose_playlist solver and preview
- [ ] Topic + total duration, optional per-video max and language (FR-5.1)
- [ ] Never exceed the total or per-video limit (FR-5.2); ISO 8601 parsing (FR-5.7); objective metadata only (FR-5.8)
- [ ] Preview shows videos, runtimes, total, language coverage, privacy, unmet constraints (FR-5.3); no write (NFR-3)

### #12 FR-5 create_playlist confirmation gate and idempotency
- [ ] Create only after explicit confirmation; reject absent, expired or changed proposals (FR-5.4)
- [ ] Appropriate OAuth permission, private by default, quota pre-check before the first write (FR-5.5)
- [ ] Report partial failures; no duplicate on retry (FR-5.6, NFR-4)

### #13 Live YouTube provider with timeouts and retries
- [ ] Official Data API v3 only (NFR-8); 10 s timeout, at most 2 retries for transient errors (NFR-1)
- [ ] Map quotaExceeded, rate limits, youtubeSignupRequired, expired tokens to clear errors (TQ-4)

### #14 MCP adapter: 9 tools, skill resources, server status
- [ ] The 9 tools of SRS 3.3 with documented structured schemas
- [ ] MCP resources for the video-to-playlist and local-check skill instructions
- [ ] `get_server_status` exposes provider mode and quota without credentials (FR-7.3)

### #15 video-to-playlist skill with evaluations
- [ ] Summarise from official metadata; similar videos; propose; explicit confirmation; create; short analysis; never claim viewing/transcript (SK-1)
- [ ] References a distilled brain note; validated and evaluated; results recorded (TQ-7)

### #16 local-check skill
- [ ] Build, run tests, start the server, call one read-only tool, report pass/fail per step (SK-2)

### #17 brain-refine and brain-query skills
- [ ] brain-refine: PARA organisation, merge duplicates, fix links, changes via PR (SK-4)
- [ ] brain-query: answer questions and draft SRS/ADR material with citations (SK-5)

### #18 Security test suite
- [ ] Minimum OAuth scopes and safe token storage; no secrets in the repo; validation of every tool parameter; hostile titles cannot bypass confirmation; fixtures and logs hold no real user data (SRS 5.4)

### #19 Scheduled live tests with a fixed budget
- [ ] CI uses fixtures/mocks only; a separate scheduled workflow runs live tests with a fixed quota budget (TQ-5)

### #20 Architecture/design docs and ADRs
- [ ] Architecture/design documentation with UML and ER diagrams; ADRs in `docs/adr/` each citing at least one distilled note (SRS 6.2)
- [ ] Close Appendix C decisions: runtime, scopes, weights/thresholds, cache TTL, demo client

### #21 Test plan, results, defect log, stage reviews
- [ ] CI/test plan and results; defect and regression-test log; stage review notes (what worked, failed, improve)

### #22 Stage 4 demo and final release
- [ ] Demonstrate FR-1 to FR-5 in an MCP client; run video-to-playlist, local-check and brain-query live
- [ ] Note -> ADR -> code -> test walkthrough; final release tag and changelog

---

## Creating the issues with the GitHub CLI

```bash
# brew install gh && gh auth login
gh label create stage-1; gh label create stage-2; gh label create stage-3; gh label create stage-4
for l in process brain backend feature security skill test ci docs release; do gh label create "$l" || true; done
# Then for each issue above, e.g.:
gh issue create --title "Repository skeleton, CI, AGENTS.md" --label process,stage-1 \
  --body "Acceptance criteria: see docs/issues.md#1 ... (paste checklist)"
```
