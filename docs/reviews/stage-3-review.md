# Stage 3 review: Testing & CI

**Deliverables:** `docs/testing/test-plan.md`, `test-results.md`, `defect-log.md`,
`skill-eval-results.md`; video-to-playlist skill with evaluations; CI workflows.

## What worked
- 211 offline tests (92 % coverage) across unit, integration, end-to-end, negative,
  over-budget and security levels. All run in seconds, with no quota.
- Fault injection in the replay provider made TQ-4 negative cases straightforward.
- Skill evaluations found a real defect in brain-query (DEF-004); end-to-end tests found
  DEF-001 in channel similarity.

## What failed / was hard
- Live behaviour (real metadata sparsity, OAuth consent screens) cannot be proven offline;
  the scheduled live workflow and a manual live run are still pending.
- Manual LLM-in-the-loop skill evaluations need a human with a configured client.

## What to improve
- Run `pytest -m live` as soon as the API key exists; compare live rankings with fixture
  expectations and adjust ADR-0004 weights if needed.
- Fill in the manual evaluation table before tagging `v0.3.0-stage3`.

_Review owners: all three members._
