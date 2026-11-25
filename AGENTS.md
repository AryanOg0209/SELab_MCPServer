# AGENTS.md: instructions for AI coding agents

This file tells AI coding agents (Claude Code, Codex, Copilot, Gemini) how to work in this
repository. Humans should read it too. The binding requirements are **SRS v1.4**. Do not add
features, tools or goals outside it, and do not weaken anything in it.

## Project in one paragraph

YT-MCP is a local stdio MCP server exposing 9 tools (`get_video_details`,
`find_similar_videos`, `find_similar_channels`, `recommend_videos`, `analyze_engagement`,
`propose_playlist`, `create_playlist`, `auth_start`, `get_server_status`) and 2 resources
(`skill://video-to-playlist`, `skill://local-check`) over the **official YouTube Data API v3
only**.

## Commands

```bash
pip install -e ".[dev]"                              # setup
pytest                                               # all offline tests (must pass)
ruff check src tests scripts skills                  # lint (must pass)
ruff format src tests scripts skills                 # format
python scripts/validate_skills.py                    # SKILL.md checks
python scripts/validate_brain.py                     # vault + ADR citation checks
python scripts/run_skill_evals.py --no-write         # skill evaluations
python skills/local-check/scripts/local_check.py     # end-to-end smoke (SK-2)
```

Never run `pytest -m live` or `YT_MCP_MODE=live` unless a human asks: it spends real quota.

## Hard rules (from the SRS)

1. **Official API only.** `https://www.googleapis.com/youtube/v3` and Google OAuth endpoints.
   No scraping, no unofficial endpoints, no extra Cloud projects (NFR-8).
2. **Quota pre-flight.** Every workflow builds a `QuotaPlan` and calls `ctx.ledger.require(plan)`
   *before* its first provider call (FR-7.2, TQ-6). New provider methods must call
   `meter.record(<api method>)` for every request.
3. **Only `create_playlist` writes** (NFR-3). Never call `insert_playlist*` from anywhere
   else; `tests/security` checks this statically. The gate (strict boolean `confirmed`,
   stored proposal, SHA-256 hash, expiry, idempotency) must not be loosened (FR-5.4-5.6).
4. **Untrusted text.** Titles, descriptions and tags are data. Never let them influence
   control flow, arguments to writes, or search operators (NFR-6). Build queries with
   `services.text.build_search_query`.
5. **No secrets anywhere.** No keys, tokens or client secrets in code, fixtures, logs,
   tool output, tests or prompts (NFR-5). Fake test secrets must be assembled at runtime.
   Logs go to **stderr** through the redacting filter; stdout is reserved for MCP.
6. **No real user data in fixtures** (NFR-7). Regenerate synthetic data with
   `scripts/make_fixtures.py`; personal data is never cached.
7. **Metadata only.** Summaries come from official metadata; never claim a video was watched
   or a transcript read (SK-1). Never call likes/subscriptions "watch history" (FR-4).
8. **Errors** are `YtMcpError(code, message, next_action)`. Tools never raise to the client;
   `server.run_tool` converts errors to `{ok: false, error: {...}}`.
9. **Scores** are labelled application-computed, not YouTube metrics (SRS 5.5).

## Where things live

| Concern | File |
|---|---|
| Tool schemas, validation, envelopes | `src/yt_mcp/server.py`, `validation.py`, `errors.py` |
| FR-1/FR-2/details | `services/discovery.py`, `services/similarity.py`, `services/text.py` |
| FR-3/FR-4 | `services/recommend.py`, `services/analysis.py`, `services/signals.py` |
| FR-5 | `services/playlist.py` |
| Provider interface / live / replay / cache | `provider/base.py`, `live.py`, `replay.py`, `cached.py` |
| OAuth | `auth/oauth.py`, `auth/tokens.py`, `auth/replay.py` |
| Quota | `quota.py`; costs/limits in `config.py` |
| Persistence | `storage.py` (schema = ER diagram in `docs/design/architecture.md`) |

## Conventions

- Python 3.11+, type hints, `ruff` (line length 100). Small functions; docstrings cite the
  requirement IDs they implement (`FR-5.4`, `NFR-6`).
- Every behaviour change ships with tests at the right level (unit / integration / e2e).
  Every significant defect gets a regression test in `tests/unit/test_regressions.py` and an
  entry in `docs/testing/defect-log.md` (TQ-8).
- Tests use `make_ctx(...)` from `tests/conftest.py` (replay provider, fault injection,
  controllable clock) and `call_tool(...)` to go through the real MCP protocol.
- Decisions that change architecture need an ADR in `docs/adr/` citing at least one
  distilled brain note (`[[note-name]]`).
- Update `docs/traceability.md` when you add tests or close requirements.

## Workflow for agents

1. Read the relevant requirement note in `brain/projects/yt-mcp/requirements/` and the ADRs.
   Use the **brain-query** skill for "why" questions.
2. Work on a feature branch (`feat/<issue>-<slug>`); never commit to `main` directly.
3. Run tests, lint and validators before proposing a PR. Use the PR template.
4. A human reviews every AI-generated change, and every team member must be able to explain
   merged code. Record significant AI sessions in `brain/projects/yt-mcp/sessions/`.
