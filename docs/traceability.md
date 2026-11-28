# Traceability matrix

Requirement -> issue -> PR -> code -> test -> skill -> brain note (SRS 6.2). Issue numbers
follow `docs/issues.md`; PR numbers follow the PR plan in `docs/development-plan.md`. Replace
"PR-n" with real GitHub PR numbers as PRs merge. Test paths are relative to `tests/`.

## Functional requirements

| Req | Issue | PR | Code | Tests (evidence) | Skill | Brain notes / ADR |
|---|---|---|---|---|---|---|
| FR-1.1 | #6 | PR-6 | `validation.parse_video_ref` | `unit/test_validation.py::test_valid_video_refs`, `::test_invalid_video_refs`, `e2e/test_negative.py::test_malformed_video_ids` | SK-1 | [[FR-1]], [[no-related-videos-endpoint]] |
| FR-1.2 | #6 | PR-6 | `services/discovery.find_similar_videos` | `e2e/test_tools_e2e.py::test_fr1_similar_videos`, `e2e/test_negative.py::test_private_or_deleted_video` | SK-1 | [[no-related-videos-endpoint]] |
| FR-1.3 | #6 | PR-6 | `services/text.py`, `services/similarity.rank_videos` | `unit/test_similarity_and_solver.py::test_rank_videos_orders_by_relevance_and_explains`, `::test_missing_tags_do_not_fail_and_are_explained`, `e2e/test_tools_e2e.py::test_fr1_source_without_tags` | SK-1 | [[tfidf-cosine-similarity]], ADR-0004 |
| FR-2.1 | #7 | PR-7 | `validation.parse_channel_ref`, `provider.resolve_channel` | `unit/test_validation.py::test_valid_channel_refs`, `::test_invalid_channel_refs`, `e2e/test_negative.py::test_unresolvable_channel` | - | [[FR-2]] |
| FR-2.2 | #7 | PR-7 | `services/discovery.find_similar_channels`, `similarity.rank_channels` | `e2e/test_tools_e2e.py::test_fr2_similar_channels`, `unit/test_regressions.py::test_def001_*` | - | [[tfidf-cosine-similarity]], ADR-0004 |
| FR-2.3 | #7 | PR-7 | `similarity.size_similarity`, `models.parse_channel` | `unit/test_similarity_and_solver.py::test_rank_channels_with_hidden_statistics`, `e2e/test_tools_e2e.py::test_fr2_hidden_statistics_source` | - | [[FR-2]] |
| FR-3.1 | #9 | PR-9 | `services/signals.collect_signals`, `auth.require` | `e2e/test_negative.py::test_not_signed_in_and_readonly_scope`, `::test_expired_token` | - | [[account-signals-no-watch-history]] |
| FR-3.2 | #9 | PR-9 | `services/recommend.py` | `e2e/test_tools_e2e.py::test_fr3_recommendations` | - | [[account-signals-no-watch-history]], ADR-0004 |
| FR-3.3 | #9 | PR-9 | `signals.collect_signals`, `signals.no_data_response` | `e2e/test_negative.py::test_one_signal_source_inaccessible`, `::test_no_signals_returns_no_data` | - | [[FR-3]] |
| FR-4.1 | #10 | PR-10 | `services/analysis.py` | `e2e/test_tools_e2e.py::test_fr4_analysis` | - | [[account-signals-no-watch-history]] |
| FR-4.2 | #10 | PR-10 | `analysis._monthly`, `analysis._compare` | `e2e/test_tools_e2e.py::test_fr4_analysis` | - | [[FR-4]] |
| FR-4.3 | #10 | PR-10 | `analysis` source labels, `data_availability` | `e2e/test_negative.py::test_one_signal_source_inaccessible` | - | [[FR-4]] |
| FR-5.1 | #11 | PR-11 | `server.propose_playlist`, `validation` | `e2e/test_negative.py::test_invalid_playlist_constraints` | SK-1 | [[FR-5]] |
| FR-5.2 | #11 | PR-11 | `playlist.select_videos` | `unit/test_similarity_and_solver.py::test_selection_never_exceeds_total`, `e2e/test_tools_e2e.py::test_fr5_propose_then_confirmed_create` | SK-1 | [[playlist-selection-greedy-knapsack]] |
| FR-5.3 | #11 | PR-11 | `playlist.propose_playlist` (preview) | `e2e/test_tools_e2e.py::test_fr5_language_constraint_and_shortfall` | SK-1 | [[FR-5]] |
| FR-5.4 | #12 | PR-12 | `playlist.create_playlist` gate | `e2e/test_playlist_gate.py::test_requires_explicit_confirmation`, `::test_absent_proposal_rejected`, `::test_changed_proposal_rejected`, `::test_expired_proposal_rejected` | SK-1 | [[prompt-injection-untrusted-metadata]], ADR-0005 |
| FR-5.5 | #12 | PR-12 | `auth.require(write)`, quota plan, private default | `e2e/test_quota_preflight.py::test_create_rejected_before_first_write_when_quota_insufficient`, `e2e/test_playlist_gate.py::test_privacy_shown_and_respected` | SK-1 | ADR-0002, ADR-0007 |
| FR-5.6 | #12 | PR-12 | idempotency, `_report` | `e2e/test_playlist_gate.py::test_retry_never_creates_duplicate`, `::test_partial_failure_reported_and_resumed_in_same_playlist`, `::test_interrupted_create_is_recovered_not_duplicated` | SK-1 | ADR-0005 |
| FR-5.7 | #11 | PR-11 | `durations.parse_iso8601_duration` | `unit/test_durations_text_models.py::test_parse_iso8601*` | - | [[iso8601-durations]] |
| FR-5.8 | #11 | PR-11 | `playlist.select_videos` (no popularity) | `unit/test_similarity_and_solver.py::test_selection_ignores_popularity` | - | [[playlist-selection-greedy-knapsack]] |
| FR-6.1 | #8 | PR-8 | `auth/oauth.py` | `integration/test_oauth.py::*` (PKCE, scopes, refresh, invalid_grant, revoke) | SK-1 | [[oauth-installed-app-pkce]], [[oauth-testing-mode-7-day-expiry]], ADR-0002 |
| FR-6.2 | #8 | PR-12 | `playlist.create_playlist` channel check, `provider/errors.no_channel_error` | `e2e/test_negative.py::test_youtube_signup_required_no_channel`, `integration/test_live_provider.py::test_youtube_signup_required_maps_to_no_channel` | SK-1 | [[youtube-api-error-reasons]] |
| FR-7.1 | #3, #13 | PR-3, PR-13 | `provider/base.py`, `live.py`, `replay.py` | `integration/test_provider_stack.py`, `integration/test_live_provider.py` | SK-2 | [[python-mcp-sdk-v2]] |
| FR-7.2 | #4 | PR-4 | `quota.py` | `e2e/test_quota_preflight.py`, `unit/test_quota_cache_storage.py` | - | [[youtube-api-quota]], ADR-0007 |
| FR-7.3 | #3, #14 | PR-3, PR-14 | `provider/cached.py`, `server.get_server_status` | `integration/test_provider_stack.py::test_cache_hit_avoids_provider_call_and_quota`, `e2e/test_tools_e2e.py::test_server_status_reports_mode_quota_and_no_secrets` | SK-2 | ADR-0003 |
| FR-7.4 | #3 | PR-3 | replay mode, cache, separate replay ledger | `unit/test_quota_cache_storage.py::test_modes_have_separate_ledgers`, `integration/test_provider_stack.py::test_cache_survives_restart_but_not_across_modes` | SK-2 | [[youtube-api-quota]] |
| FR-8.1 | #5 | PR-5 | `validation.py`, `errors.py`, `server.run_tool` | `security/test_security.py::test_every_tool_parameter_is_validated`, `e2e/test_negative.py::*` | - | [[youtube-api-error-reasons]] |

## Non-functional requirements

| Req | Issue | Code | Tests | Notes / ADR |
|---|---|---|---|---|
| NFR-1 | #13 | `provider/live._request`, `config.http_*` | `integration/test_live_provider.py::test_timeout_configured_to_10_seconds`, `::test_transient_timeout_retried_at_most_twice`, `integration/test_provider_stack.py::test_cache_hit_avoids_provider_call_and_quota` | [[youtube-api-error-reasons]] |
| NFR-2 | #3 | `provider/base.chunks`, `cached.py` | `integration/test_provider_stack.py::test_batching_counts_one_call_per_50_ids`, `integration/test_live_provider.py::test_get_videos_batches_and_uses_api_key` | ADR-0003 |
| NFR-3 | #12 | `playlist.propose_playlist` (no write), gate | `e2e/test_tools_e2e.py::test_fr5_propose_then_confirmed_create`, `security/test_security.py::test_only_create_playlist_reaches_write_methods` | ADR-0005 |
| NFR-4 | #12 | per-item state, resume, marker recovery | `e2e/test_playlist_gate.py::test_partial_failure_reported_and_resumed_in_same_playlist`, `::test_quota_stop_marks_remaining_skipped` | ADR-0005 |
| NFR-5 | #8 | `auth/tokens.py`, `logging_setup.py`, scopes | `security/test_security.py::test_minimum_oauth_scopes`, `::test_token_never_in_tool_output_or_logs`, `::test_log_redaction`, `integration/test_oauth.py::test_code_exchange_stores_protected_token` | [[oauth-installed-app-pkce]] |
| NFR-6 | #5, #12 | `validation.py`, `text.build_search_query`, strict boolean | `security/test_security.py::test_hostile_titles_cannot_bypass_confirmation`, `::test_search_query_from_hostile_title_is_sanitised` | [[prompt-injection-untrusted-metadata]] |
| NFR-7 | #3, #8 | TTL clamp, no personal caching, token deletion | `security/test_security.py::test_fixtures_hold_no_real_user_data`, `integration/test_provider_stack.py::test_personal_data_is_not_cached`, `integration/test_oauth.py::test_refresh_invalid_grant_deletes_token_7_day_expiry` | [[youtube-developer-policies-caching]] |
| NFR-8 | #13 | `provider/live.BASE_URL` only | code review + `security/test_security.py::test_repository_contains_no_secrets` | [[youtube-api-quota]] |

## Test and skill requirements

| Req | Evidence |
|---|---|
| TQ-1 | `tests/unit/` (validation, durations, TF-IDF, similarity, solver, quota, cache) |
| TQ-2 | `tests/integration/` (live provider with mocked HTTP, OAuth, provider + cache + ledger stack) |
| TQ-3 | `tests/e2e/test_tools_e2e.py`: FR-1..FR-5 through the MCP client; `local-check` over real stdio |
| TQ-4 | `tests/e2e/test_negative.py`, `tests/integration/test_live_provider.py` |
| TQ-5 | `.github/workflows/ci.yml` (`YT_MCP_MODE=replay`, live excluded); `.github/workflows/live-tests.yml` + `tests/live/` (20 units / 2 searches) |
| TQ-6 | `tests/e2e/test_quota_preflight.py` |
| TQ-7 | `scripts/run_skill_evals.py` -> `docs/testing/skill-eval-results.md`; `skills/*/evals/evals.json` |
| TQ-8 | `tests/unit/test_regressions.py`, `tests/unit/test_brain_and_skills.py::test_def004_*`, `docs/testing/defect-log.md` |
| Security | `tests/security/test_security.py` |
| SK-1 | `skills/video-to-playlist/` - evals V2P-1..7 - [[prompt-injection-untrusted-metadata]] |
| SK-2 | `skills/local-check/` - evals LC-1..2 - [[mcp-stdio-tools-resources]] |
| SK-3 | `skills/brain-ingest/` - evals BI-1..2 - `brain/log.md` |
| SK-4 | `skills/brain-refine/` - evals BR-1..3 |
| SK-5 | `skills/brain-query/` - evals BQ-1..4 |

## SRS audit follow-up

DEF-006 through DEF-011 link the audit corrections to regression coverage in the
[defect log](testing/defect-log.md). The [live acceptance note](../brain/projects/yt-mcp/live-acceptance.md)
records the manual Windows verification and distinguishes it from scheduled CI.

## Example walkthrough: note -> ADR -> code -> test (Stage 4)

[[prompt-injection-untrusted-metadata]] (brain/resources) -> **ADR-0005** (confirmation gate)
-> `src/yt_mcp/services/playlist.py::create_playlist` (`confirmed is not True`, hash check)
+ `server.py` (`StrictBool`) -> `tests/security/test_security.py::test_hostile_titles_cannot_bypass_confirmation`
and `tests/e2e/test_playlist_gate.py::test_requires_explicit_confirmation` -> skill
`video-to-playlist` step 5 -> eval V2P-3.
