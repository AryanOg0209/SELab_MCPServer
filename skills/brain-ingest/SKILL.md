---
name: brain-ingest
description: Capture new source material and research summaries into the team's Obsidian second brain (brain/inbox/), link them to requirement IDs with wikilinks, and record the run in brain/log.md. Use when you read documentation, a paper, an API page or have a design discussion worth keeping.
license: MIT
metadata:
  requirements: "SK-3"
  version: "1.0"
---

# brain-ingest (SK-3)

Add one note per source to `brain/inbox/`. Every run is appended to `brain/log.md`.

## Steps

1. Read the source yourself. Write a summary **in your own words** (no copied paragraphs):
   - 3-8 bullet "Key points", each checkable against the source.
   - "Implications for YT-MCP": what it changes in our design, with requirement wikilinks
     such as `[[FR-5]]`, `[[NFR-5]]`, `[[TQ-4]]`.
   - "Open questions" if any.
2. Save the summary to a temporary markdown file (body only, no frontmatter).
3. Run:

```bash
python skills/brain-ingest/scripts/brain_ingest.py \
  --title "YouTube API quota costs" \
  --source "https://developers.google.com/youtube/v3/determine_quota_cost" \
  --tags youtube-api quota \
  --requirements FR-7 NFR-2 \
  --author "Your Name" \
  --body-file /path/to/summary.md
```

4. The script creates `brain/inbox/<slug>.md` with the standard frontmatter
   (`status: inbox`), adds `[[FR-x]]` links for each requirement, and logs the run.
5. Open a PR with the new note (SRS 6.2: brain changes are reviewed like code).
6. When the note is reviewed and stable, run **brain-refine** to move it into PARA.

## Rules

- Never paste secrets, tokens or personal data into notes or AI tools.
- If an AI tool helped write the summary, keep `ai_assisted: true` (default) and verify
  every key point against the source before the PR.
- One source per note; link related notes with `[[note-name]]`.

## References (second brain)

- [Agent Skills format](../../brain/resources/agent-skills-format.md)
- Vault entry point: [brain/index.md](../../brain/index.md)
