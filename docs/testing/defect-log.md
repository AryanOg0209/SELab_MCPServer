# Defect and regression-test log (TQ-8)

Significant defects found during development, each with a regression test.

| ID | Date | Found by | Area / Req | Symptom | Root cause | Fix | Regression test | Status |
|---|---|---|---|---|---|---|---|---|
| DEF-001 | 2026-11-25 | e2e test `test_fr2_similar_channels` | FR-2.2 | `@pythontutorhub` matched "Strum Lab" (guitar) as the most similar channel | `_channel_query` dropped every token that appears in the channel title, so "python" was never searched | keep title words (the source channel is filtered from results anyway) | `tests/unit/test_regressions.py::test_def001_*` | fixed |
| DEF-002 | 2026-11-25 | manual review of `propose_playlist` output | FR-5.2, FR-5.8 | "python beginners" proposal contained "Guitar Strumming Patterns for Beginners" | relevance threshold accepted a video matching only one generic topic term | require >= 60 % topic-term coverage in addition to cosine >= 0.05 (`min_topic_coverage`) | `tests/unit/test_regressions.py::test_def002_*` | fixed |
| DEF-003 | 2026-11-25 | fixture ID length check | TQ-5 test data | fixture video `pyPackag01` had 10 characters (invalid YouTube ID) | typo in generator | renamed to `pyPackage01`, added fixture validation | `tests/unit/test_regressions.py::test_def003_*` | fixed |
| DEF-004 | 2026-11-25 | skill evaluation BQ-2 | SK-5 | brain-query did not find the related-videos note for "why can't we get related videos" | tokenizer kept hyphens, so `related-videos` was one token; question stop-words not filtered | split on hyphens (keep dots for `search.list`), extend stop-words | `tests/unit/test_brain_and_skills.py::test_def004_*` | fixed |
| DEF-005 | 2026-11-25 | first live run (`scripts/run_full_demo.sh`) | FR-1.3, FR-3.2 | live similarity reasons and the FR-3 interest profile were dominated by `https`, `com`, `www`, `youtu` | real descriptions are full of links; fixtures had none, so the tokenizer never saw them | strip URLs/emails/@mentions before tokenising; add link/social boilerplate stop-words | `tests/unit/test_regressions.py::test_def005_*` | fixed (verified live) |
| DEF-006 | 2026-11-28 | SRS audit | FR-5.3 | Small duration shortfalls were omitted | The preview only flagged totals below 90% | Report any positive shortfall | `tests/unit/test_regressions.py::test_def006_proposal_reports_small_duration_shortfall` | Fixed |
| DEF-007 | 2026-11-28 | SRS audit | FR-5.2 | A different language variant could pass the requested filter | The comparison discarded language subtags | Compare the requested subtags and report unknown variants | `tests/unit/test_regressions.py::test_def007_explicit_language_variant_requires_matching_metadata` | Fixed |
| DEF-008 | 2026-11-28 | SRS audit | FR-3.3, FR-4.3 | Failed playlists were hidden when other playlists were readable | The collector dropped individual failures | Report source availability alongside sample limits | `tests/unit/test_regressions.py::test_def008_failed_playlist_source_is_visible_in_both_tools` | Fixed |
| DEF-009 | 2026-11-28 | SRS audit | FR-5.4, FR-5.6, NFR-4 | Interrupted writes could be resent or resumed across accounts | Write outcomes and ownership were not recorded durably | Claim each write in SQLite and reconcile uncertain outcomes under the original channel | `tests/e2e/test_playlist_gate.py`, `tests/integration/test_live_provider.py` | Covered offline |
| DEF-010 | 2026-11-28 | SRS audit | FR-7.2, NFR-1 | Dispatch and retries could overspend the plan, and exhausted quota blocked cached reads | The ledger checked estimates and charged after responses | Reserve both buckets and charge network attempts before dispatch | `tests/e2e/test_quota_preflight.py`, `tests/unit/test_quota_cache_storage.py` | Covered offline |
| DEF-011 | 2026-11-28 | SRS audit | NFR-5, NFR-7 | Idle caches could retain expired rows and Windows token ACLs were unchecked | Cleanup depended on access and file permissions were POSIX-only | Purge during server operation and protect Windows tokens using DPAPI and a verified ACL | `tests/unit/test_quota_cache_storage.py`, `tests/integration/test_oauth.py` | Covered offline |

## Process

1. Open a GitHub issue labelled `bug` with steps to reproduce.
2. Write a failing test first (`tests/unit/test_regressions.py`, named `test_defNNN_*`).
3. Fix on `fix/<issue>-<slug>`, add a row here, reference the issue in the PR.
