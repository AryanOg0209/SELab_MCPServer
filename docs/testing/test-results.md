# Test results

## Run of 25 Nov 2026 (local, before first push)

Environment: macOS (Darwin 24.1), Python 3.12.4, `mcp` 2.3.0, replay mode, no network.

| Suite | Command | Result |
|---|---|---|
| Unit (TQ-1, TQ-8) | `pytest tests/unit` | **93 passed** |
| Integration (TQ-2) | `pytest tests/integration` | **28 passed** |
| End-to-end + negative + over-budget (TQ-3, TQ-4, TQ-6) | `pytest tests/e2e` | **55 passed** |
| Security (SRS 5.4) | `pytest tests/security` | **35 passed** |
| **Total** | `pytest` | **211 passed**, 3 live tests deselected |
| Live (TQ-5) | `pytest -m live tests/live` | 3 skipped (no `YT_MCP_API_KEY` locally) - **to run** |
| Coverage | `pytest --cov=yt_mcp` | **92 %** of 2,069 statements |
| Lint / format | `ruff check`, `ruff format --check` | pass / 67 files formatted |
| Skill validation | `python scripts/validate_skills.py` | 5 skills OK |
| Brain validation | `python scripts/validate_brain.py` | 50 notes + 7 ADR citations OK |
| Skill evaluations (TQ-7) | `python scripts/run_skill_evals.py` | **18/18 passed** (see `skill-eval-results.md`) |
| local-check (SK-2) | `python skills/local-check/scripts/local_check.py` | build, tests, start_server (9 tools, 2 resources), read_only_call: PASS |
| Secret scan | `python scripts/scan_secrets.py` | 0 findings |

## CI runs

Fill in after the first push: link to the GitHub Actions run for each stage tag.

| Date | Commit / tag | CI run | Result | Notes |
|---|---|---|---|---|
| | `v0.1.0-stage1` | | | |
| | `v0.3.0-stage3` | | | |

## Live smoke test

To be run by Aryan with a real API key and OAuth client before the demo:

| Date | Test | Units used | Result | Notes |
|---|---|---|---|---|
| 2026-11-25 | `pytest -m live tests/live` | <= 20 | 3 passed | first contact with the real API |
| 2026-11-25 | `scripts/run_full_demo.sh`: OAuth in browser, FR-1..FR-5 live, private 17-video playlist created, retry -> `already_created` | ~940 (incl. 17 inserts) | pass | found DEF-005 (link noise), fixed and re-verified live |
