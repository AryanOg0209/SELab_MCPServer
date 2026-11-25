---
name: brain-query
description: Answer project questions and draft SRS or ADR material from the team's second brain, citing the linked notes for every claim. Use when someone asks why a design decision was made, what an API constraint is, or needs a cited draft for an ADR or design document.
license: MIT
metadata:
  requirements: "SK-5"
  version: "1.0"
---

# brain-query (SK-5)

Answer from the vault, not from memory. Every factual sentence carries a citation.

## Steps

1. Search the vault:

```bash
python skills/brain-query/scripts/brain_query.py "why is search.list limited" --top 5
```

   The script ranks notes (title and tag matches weigh more), prints each note's path,
   wikilink and the best-matching lines with line numbers, and logs the query in
   `brain/log.md` (use `--no-log` for dry runs).
2. Open the top notes and read the relevant sections fully.
3. Write the answer. After each claim cite the note: `([[youtube-api-quota]])`.
   If the notes do not cover something, say so explicitly ("not in the second brain") and
   suggest a **brain-ingest** run instead of guessing.
4. For an ADR draft, copy `docs/adr/template.md`, fill Context / Options / Decision /
   Consequences, and list the cited notes under "Evidence". Every ADR must cite at least
   one distilled note (SRS 6.2).

## Output format

```
Answer: <2-6 sentences with [[note]] citations>
Sources: [[note-a]] (brain/resources/note-a.md:12-18), [[note-b]] ...
Gaps: <what the vault does not cover, or "none">
```

## References (second brain)

- Vault entry point: [brain/index.md](../../brain/index.md)
- [YouTube API quota](../../brain/resources/youtube-api-quota.md)
