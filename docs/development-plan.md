# Development plan and task breakdown

SRS v1.4 was finalised on 9 Nov 2026, with about 20 days planned to final submission
(**assumed: Sat 29 Nov 2026**; adjust if the course calendar differs). Today is 25 Nov 2026.

## 1. Ownership split

Each member owns an area: they review AI-drafted code in it, open its PRs, defend it in the
viva, and own the matching brain notes. Everyone shares skills, brain, CI and docs.

| Member | Area | Modules | Requirements | Brain notes owned |
|---|---|---|---|---|
| **Aryan Malik** (A) | Provider, OAuth, quota, cache | `provider/*`, `auth/*`, `quota.py`, `storage.py`, `config.py` | FR-6, FR-7, NFR-1, NFR-2, NFR-5, NFR-7, NFR-8, TQ-5, TQ-6 | youtube-api-quota, oauth-installed-app-pkce, oauth-testing-mode-7-day-expiry, youtube-api-error-reasons, youtube-developer-policies-caching, quota-management (area) |
| **Kabir Ahuja** (B) | Similarity, recommendations, analysis | `services/text.py`, `similarity.py`, `discovery.py`, `signals.py`, `recommend.py`, `analysis.py` | FR-1, FR-2, FR-3, FR-4, ADR-0004 | no-related-videos-endpoint, tfidf-cosine-similarity, account-signals-no-watch-history, python-mcp-sdk-v2 |
| **Naman Jindal** (C) | Playlist solver, confirmation gate, MCP tools, skills | `services/playlist.py`, `server.py`, `validation.py`, `errors.py`, `skills/*` | FR-5, FR-8, NFR-3, NFR-4, NFR-6, SK-1, SK-2, security tests | iso8601-durations, playlist-selection-greedy-knapsack, prompt-injection-untrusted-metadata, mcp-stdio-tools-resources, agent-skills-format, security-and-privacy |
| Shared | Process | `brain/`, `docs/`, `.github/`, `scripts/` | SK-3..SK-5, TQ-7, TQ-8, SRS 6.2 | requirement notes, session notes |

## 2. Build order (as executed)

Follows the master plan: provider + fixtures -> FR-1/FR-2 -> OAuth + FR-3/FR-4 -> FR-5 + gate
-> skills + tests -> CI -> demo.

| Step | Work | Status (25 Nov) | Tests |
|---|---|---|---|
| 1 | Config, errors, validation, ISO 8601, models + parsers | done | `tests/unit/test_validation.py`, `test_durations_text_models.py` |
| 2 | Provider interface, replay provider, synthetic fixtures, cache, SQLite, quota ledger | done | `tests/integration/test_provider_stack.py`, `tests/unit/test_quota_cache_storage.py` |
| 3 | TF-IDF/cosine, FR-1, FR-2 | done | `tests/unit/test_similarity_and_solver.py`, `tests/e2e/test_tools_e2e.py` |
| 4 | OAuth (loopback + PKCE), token store, live provider with retries | done (mock-tested); **live check pending** | `tests/integration/test_oauth.py`, `test_live_provider.py` |
| 5 | Signals, FR-3, FR-4 | done | e2e + negative tests |
| 6 | FR-5 solver, proposal store, confirmation gate, idempotency | done | `tests/e2e/test_playlist_gate.py`, `test_quota_preflight.py` |
| 7 | MCP adapter (9 tools, 2 resources), stdio entry point | done | e2e, `local-check` |
| 8 | Skills + evals, brain scripts, validators | done | `scripts/run_skill_evals.py`, `tests/unit/test_brain_and_skills.py` |
| 9 | CI (lint, test matrix, build, secrets, skills, brain) + scheduled live tests | done (runs after first push) | `.github/workflows/` |
| 10 | Docs: design/UML/ER, ADRs, test plan/results, defect log, reviews | drafted | - |

## 3. Remaining day-by-day plan

| Day | Aryan (A) | Kabir (B) | Naman (C) |
|---|---|---|---|
| **Tue 25 Nov** | Push skeleton PR (#1); create issues (`docs/issues.md`); set branch protection | Review PR #1; verify own brain notes vs sources | Review PR #1; verify own brain notes vs sources |
| **Wed 26 Nov** | PRs #3, #4, #8, #13 (provider/quota/OAuth). Set up Google Cloud project, API key, OAuth client (Testing) | PRs #6, #7, #9, #10 (FR-1..FR-4); tune weights on fixtures if needed (ADR-0004) | PRs #5, #11, #12, #14 (validation, FR-5, adapter) |
| **Thu 27 Nov** | Live smoke test: `pytest -m live`, then manual OAuth sign-in with `auth_start`; record results | PRs #20 (design docs, ADR review -> mark ADRs Accepted) | PRs #15-#18 (skills, security tests); run manual LLM skill evals in Claude Desktop |
| **Fri 28 Nov** | Stage 3 tag `v0.3.0-stage3`; fill `docs/testing/test-results.md` from CI | Stage review notes (what worked / failed / improve) | Demo rehearsal (replay, then live) with `docs/demo-script.md` |
| **Sat 29 Nov** | Final checks, `v1.0.0` tag | Note -> ADR -> code -> test walkthrough rehearsal | Live demo |

Each PR is reviewed by a different member (CONTRIBUTING.md). Merge order: #1 -> #3/#4/#5 ->
#6/#7/#8/#13 -> #9/#10/#11 -> #12/#14 -> #15-#22.

## 4. PR plan (one PR per issue, reviewable size)

| PR | Closes | Branch | Content | Reviewer |
|---|---|---|---|---|
| PR-1 | #1, #2 | `feat/1-skeleton-ci` | pyproject, CI, AGENTS.md, README, CONTRIBUTING, vault + notes, validators | B |
| PR-3 | #3 | `feat/3-provider-replay-cache` | `provider/base,replay,cached`, `storage.py`, fixtures | C |
| PR-4 | #4 | `feat/4-quota-ledger` | `quota.py`, pre-flight tests | B |
| PR-5 | #5 | `feat/5-validation-errors` | `validation.py`, `errors.py` | A |
| PR-6 | #6 | `feat/6-fr1-similar-videos` | `text.py`, `similarity.py`, `discovery.py` (FR-1) | C |
| PR-7 | #7 | `feat/7-fr2-similar-channels` | FR-2 | A |
| PR-8 | #8 | `feat/8-oauth` | `auth/*` | C |
| PR-9 | #9 | `feat/9-fr3-recommend` | `signals.py`, `recommend.py` | A |
| PR-10 | #10 | `feat/10-fr4-analysis` | `analysis.py` | C |
| PR-11 | #11 | `feat/11-fr5-propose` | solver + proposal store | B |
| PR-12 | #12 | `feat/12-fr5-create-gate` | confirmation gate, idempotency | A |
| PR-13 | #13 | `feat/13-live-provider` | `provider/live.py`, `provider/errors.py` | B |
| PR-14 | #14 | `feat/14-mcp-adapter` | `server.py`, `__main__.py`, logging | A |
| PR-15..17 | #15-#17 | `skill/*` | skills + evals | rotating |
| PR-18 | #18 | `test/18-security` | security tests, secret scanner | B |
| PR-19 | #19 | `ci/19-live-tests` | scheduled live workflow | C |
| PR-20..22 | #20-#22 | `docs/*` | design, ADRs, testing docs, reviews, demo | rotating |

> The code was bootstrapped in a single AI-assisted session (recorded in the brain). To keep
> the reviewed-PR history the SDLC requires, split it into the PRs above rather than pushing
> one large commit to `main`.

## 5. Risks

| Risk | Mitigation |
|---|---|
| search.list quota model differs from SRS | costs are configuration (`YT_MCP_COST_SEARCH_UNITS`); ledger enforces either |
| OAuth Testing-mode token expires before demo | re-run `auth_start` the day before; demo can fall back to replay mode |
| Live API returns sparse metadata (no tags/language) | features renormalise; language filter reports exclusions instead of guessing |
| Demo network failure | replay mode + MCP Inspector fallback (ADR-0006) |
| Member cannot explain AI-drafted code | ownership table above; review + walkthrough before merge |
