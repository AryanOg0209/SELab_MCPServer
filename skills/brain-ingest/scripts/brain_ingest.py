"""brain-ingest (SK-3): create an inbox note from a summary and log the run.

python skills/brain-ingest/scripts/brain_ingest.py --title T --source URL --tags a b \
    --requirements FR-1 --author "Name" --body-file summary.md
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

import brainlib  # noqa: E402


def ingest(
    title: str,
    body: str,
    sources: list[str],
    tags: list[str],
    requirements: list[str],
    author: str,
    root: Path | None = None,
    ai_assisted: bool = True,
    slug: str | None = None,
) -> Path:
    base = brainlib.vault(root)
    slug = brainlib.slugify(slug or title)
    existing = brainlib.note_index(root)
    if slug in existing:
        raise SystemExit(
            f"A note named '{slug}' already exists at {existing[slug]}; use brain-refine merge."
        )
    if not body.strip():
        raise SystemExit("Summary body is empty.")
    req_links = " ".join(f"[[{r}]]" for r in requirements)
    if req_links and req_links not in body:
        body = body.rstrip() + f"\n\n## Related requirements\n\n{req_links}\n"
    if sources and "## Sources" not in body:
        body = body.rstrip() + "\n\n## Sources\n\n" + "\n".join(f"- {s}" for s in sources) + "\n"
    meta = {
        "title": title,
        "type": "research",
        "status": "inbox",
        "created": brainlib.today(),
        "updated": brainlib.today(),
        "authors": [author],
        "tags": tags,
        "requirements": requirements,
        "sources": sources,
        "ai_assisted": ai_assisted,
    }
    path = base / "inbox" / f"{slug}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(brainlib.dump_note(meta, f"# {title}\n\n{body.strip()}\n"), encoding="utf-8")
    brainlib.append_log(
        "brain-ingest",
        author,
        f"added [[{slug}]] to inbox ({', '.join(requirements) or 'no reqs'})",
        root,
    )
    return path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--title", required=True)
    ap.add_argument("--source", action="append", default=[])
    ap.add_argument("--tags", nargs="*", default=[])
    ap.add_argument("--requirements", nargs="*", default=[])
    ap.add_argument("--author", required=True)
    ap.add_argument("--body-file", help="markdown summary; reads stdin if omitted")
    ap.add_argument("--vault", type=Path, default=None)
    ap.add_argument("--no-ai", action="store_true", help="summary written without AI assistance")
    ap.add_argument("--slug", help="note file name (defaults to a slug of the title)")
    a = ap.parse_args()
    body = Path(a.body_file).read_text(encoding="utf-8") if a.body_file else sys.stdin.read()
    path = ingest(
        a.title, body, a.source, a.tags, a.requirements, a.author, a.vault, not a.no_ai, a.slug
    )
    print(
        f"created {path.relative_to(brainlib.ROOT) if path.is_relative_to(brainlib.ROOT) else path}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
