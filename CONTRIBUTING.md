# Contributing and branching strategy

Applies to code, skills **and** second-brain changes (SRS 6.2: reviewed PRs for all three).

## Branching strategy (GitHub Flow with release tags)

```
main ──●────────●──────────●────────●──── (protected; always green; tagged releases)
        \      / \        /  \      /
         feat/7-quota-ledger  docs/12-adr-002   brain/ingest-quota-notes
```

| Branch | Purpose | Example |
|---|---|---|
| `main` | Protected, always passing CI. Only merged PRs. Releases are tags on `main`. | `v0.1.0-stage1` |
| `feat/<issue>-<slug>` | New behaviour (one issue) | `feat/9-fr5-confirmation-gate` |
| `fix/<issue>-<slug>` | Defect fix + regression test | `fix/21-channel-query-title-words` |
| `test/<issue>-<slug>` | Tests only | `test/14-negative-quota` |
| `docs/<issue>-<slug>` | Docs, ADRs, design | `docs/12-adr-002-scopes` |
| `brain/<slug>` | Vault changes (ingest/refine) | `brain/ingest-oauth-notes` |
| `skill/<name>` | SKILL.md and skill scripts | `skill/video-to-playlist-evals` |
| `ci/<slug>` | Workflow changes | `ci/add-gitleaks` |

Rules:

- Branch from up-to-date `main`; keep branches short-lived (at most 2 days); rebase onto `main`
  before merge.
- **Squash-merge** with a Conventional-Commit title: `feat(fr5): confirmation gate (#9)`.
- `main` protection (GitHub settings -> Branches): require a PR, **1 approving review from
  another member**, all CI checks green (`lint`, `test`, `build`, `secrets`, `skills`,
  `brain`), and linear history.
- Never force-push to `main`. Never commit secrets (CI blocks them; rotate any leaked key at once).

## Commits

Conventional Commits: `feat:`, `fix:`, `test:`, `docs:`, `refactor:`, `ci:`, `chore:`,
`brain:`. Reference the issue (`Refs #9`) and requirement IDs in the body. Make small,
incremental commits.

## Pull requests

Use the PR template. A PR must:

1. link its issue and list requirement IDs (FR/NFR/TQ/SK);
2. include tests at the right level, or explain why none are needed;
3. pass CI;
4. update `docs/traceability.md` (and `CHANGELOG.md` under *Unreleased* for user-visible changes);
5. state whether AI tools were used and confirm a human reviewed every AI-generated line.

**Reviewer checklist:** requirement satisfied? tests meaningful (they would fail without the
change)? no secrets or real user data? quota pre-flight present for new API calls? writes
only via `create_playlist`? errors carry `next_action`? the reviewer can explain the code?

## Releases

- Version in `pyproject.toml` and `src/yt_mcp/__init__.py`; changelog in `CHANGELOG.md`
  (Keep a Changelog).
- Tag per stage on `main`: `v0.1.0-stage1`, `v0.2.0-stage2`, `v0.3.0-stage3`, `v1.0.0`
  (final, Stage 4). Run `python scripts/run_skill_evals.py --stage "<stage>"` before each tag (TQ-7).

## AI usage policy (SRS 6.2)

- AI may draft code, tests, docs and notes. **A human reviews every AI change before merge.**
- Every team member must be able to explain any merged code, skill or document.
- Record significant AI sessions in `brain/projects/yt-mcp/sessions/`.
- Never paste secrets, tokens or personal data into AI tools.
