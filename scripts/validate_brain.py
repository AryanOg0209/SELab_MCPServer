"""Validate the second brain (CI step; SRS 6.2 "validation of brain notes (schema and broken
links)").

Checks:
  * PARA folders, index.md and log.md exist
  * every note has frontmatter with title/type/status/created/tags and valid values
  * notes in resources/ are distilled; notes in inbox/ have status inbox
  * every [[wikilink]] resolves to a note in the vault
  * at least 10 research notes exist (Stage 1)
  * every ADR in docs/adr/ cites at least one distilled brain note
Exit code 1 on any failure.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import brainlib  # noqa: E402

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def validate(root: Path | None = None, adr_dir: Path | None = None) -> list[str]:
    base = brainlib.vault(root)
    errors: list[str] = []
    for folder in brainlib.PARA:
        if not (base / folder).is_dir():
            errors.append(f"missing PARA folder brain/{folder}/")
    for special in ("index.md", "log.md"):
        if not (base / special).exists():
            errors.append(f"missing brain/{special}")

    index = brainlib.note_index(root)
    research = 0
    for path in brainlib.note_files(root):
        rel = path.relative_to(base)
        meta, body = brainlib.parse_note(path.read_text(encoding="utf-8"))
        if not meta:
            errors.append(f"{rel}: missing frontmatter")
            continue
        for key in brainlib.REQUIRED_KEYS:
            if key not in meta or meta[key] in ("", None):
                errors.append(f"{rel}: frontmatter key '{key}' missing")
        if meta.get("type") not in brainlib.NOTE_TYPES:
            errors.append(f"{rel}: invalid type '{meta.get('type')}'")
        if meta.get("status") not in brainlib.STATUSES:
            errors.append(f"{rel}: invalid status '{meta.get('status')}'")
        if "created" in meta and not DATE_RE.match(str(meta["created"])):
            errors.append(f"{rel}: created must be YYYY-MM-DD")
        if not isinstance(meta.get("tags", []), list):
            errors.append(f"{rel}: tags must be a list")
        top = rel.parts[0]
        if top == "resources" and meta.get("status") != "distilled":
            errors.append(f"{rel}: notes in resources/ must have status distilled")
        if top == "inbox" and meta.get("status") != "inbox":
            errors.append(f"{rel}: notes in inbox/ must have status inbox")
        if meta.get("type") == "research":
            research += 1
            if not meta.get("sources"):
                errors.append(f"{rel}: research notes must list sources")
        for link in brainlib.wikilinks(body):
            if link.lower() not in index:
                errors.append(f"{rel}: broken wikilink [[{link}]]")

    if research < 10:
        errors.append(f"only {research} research notes; Stage 1 requires at least 10")

    adr_dir = adr_dir or brainlib.ROOT / "docs" / "adr"
    for adr in sorted(adr_dir.glob("[0-9][0-9][0-9][0-9]-*.md")):
        links = brainlib.wikilinks(adr.read_text(encoding="utf-8"))
        cited = []
        for link in links:
            p = index.get(link.lower())
            if (
                p
                and brainlib.parse_note(p.read_text(encoding="utf-8"))[0].get("status")
                == "distilled"
            ):
                cited.append(link)
            elif not p:
                errors.append(f"docs/adr/{adr.name}: broken wikilink [[{link}]]")
        if not cited:
            errors.append(f"docs/adr/{adr.name}: must cite at least one distilled brain note")
    return errors


def main() -> int:
    errors = validate()
    for e in errors:
        print(f"ERROR {e}")
    n = len(brainlib.note_files())
    print(f"validated {n} brain note(s) + ADR citations: {'FAIL' if errors else 'OK'}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
