---
title: Agent Skills format
type: research
status: distilled
created: 2026-11-25
updated: 2026-11-25
authors: [Naman Jindal]
tags: [skills, agents]
requirements: [SK-1, SK-2, SK-3, SK-4, SK-5, TQ-7]
sources: [https://agentskills.io/specification, https://docs.anthropic.com/en/docs/agents-and-tools/agent-skills/overview]
ai_assisted: true
---
# Agent Skills format

## Key points

- A skill is a folder containing `SKILL.md`, with YAML frontmatter followed by Markdown instructions.
- Required frontmatter:
  - `name`: lowercase letters, digits and hyphens, at most 64 characters, matching the folder name;
  - `description`: at most 1024 characters, saying **what** the skill does and **when** to use it.
- Optional fields include `license`, `metadata` and `allowed-tools`.
- Optional sub-folders: `scripts/` (executable helpers), `references/`, `assets/`.
- **Progressive disclosure:** agents first read only name and description, then load the body when the skill is relevant, so the description must contain trigger words.

## Implications for YT-MCP

- Five skills under `skills/`: video-to-playlist ([[SK-1]]), local-check ([[SK-2]]), brain-ingest ([[SK-3]]), brain-refine ([[SK-4]]), brain-query ([[SK-5]]).
- `scripts/validate_skills.py` checks the frontmatter rules, naming, and that every skill links at least one distilled brain note (SRS 6.1). It runs in CI.
- Skill evaluations (`skills/*/evals/evals.json`, `scripts/run_skill_evals.py`) run before each stage submission and their results are recorded ([[TQ-7]]).

## Related requirements

[[SK-1]] [[SK-2]] [[SK-3]] [[SK-4]] [[SK-5]] [[TQ-7]]

## Sources

- https://agentskills.io/specification
- https://docs.anthropic.com/en/docs/agents-and-tools/agent-skills/overview
