---
name: brain-refine
description: Organise second-brain notes into PARA folders (projects, areas, resources, archive), mark them distilled, merge duplicates, fix broken wikilinks and regenerate brain/index.md. Use after notes have been ingested and reviewed, or when the vault validator reports broken links or duplicates.
license: MIT
metadata:
  requirements: "SK-4"
  version: "1.0"
---

# brain-refine (SK-4)

Keep the vault tidy. Every change is logged in `brain/log.md` and submitted via PR.

## Commands

```bash
# 1. See what needs attention (inbox notes, duplicates, broken links)
python skills/brain-refine/scripts/brain_refine.py report

# 2. Distil an inbox note into a PARA folder
python skills/brain-refine/scripts/brain_refine.py move youtube-api-quota --to resources --author "Your Name"

# 3. Merge a duplicate into the note that should survive (links are rewritten)
python skills/brain-refine/scripts/brain_refine.py merge quota-notes-old --into youtube-api-quota --author "Your Name"

# 4. Fix broken wikilinks that differ only by case/spacing, list the rest
python skills/brain-refine/scripts/brain_refine.py fix-links --author "Your Name"

# 5. Regenerate the note listing in brain/index.md
python skills/brain-refine/scripts/brain_refine.py index
```

## Steps

1. Run `report`. For each inbox note decide the PARA destination:
   - `projects/yt-mcp` - specific to delivering this project (plans, sessions, requirement notes)
   - `areas` - ongoing responsibilities (quota management, security and privacy)
   - `resources` - reusable reference knowledge (API facts, algorithms, protocols)
   - `archive` - no longer relevant
2. Before moving, re-read the note: key points accurate, requirement links present,
   sources listed. Edit if needed.
3. `move` it (sets `status: distilled`, updates `updated:`), then `index`.
4. Resolve duplicates with `merge`; fix links with `fix-links`. Remaining broken links
   must be fixed by hand.
5. Run `python scripts/validate_brain.py`; it must pass. Open a PR.

## References (second brain)

- [Agent Skills format](../../brain/resources/agent-skills-format.md)
- Vault entry point: [brain/index.md](../../brain/index.md)
