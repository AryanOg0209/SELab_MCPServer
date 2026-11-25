"""brain-refine (SK-4): PARA organisation, duplicate merging, link fixing, index regeneration.

Sub-commands: report | move <note> --to <para> | merge <note> --into <note> | fix-links | index
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

import brainlib  # noqa: E402

INDEX_START, INDEX_END = "<!-- index:start -->", "<!-- index:end -->"


def _title_tokens(title: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", title.lower()) if len(t) > 2}


def duplicates(root: Path | None = None, threshold: float = 0.7) -> list[tuple[str, str, float]]:
    notes = []
    for p in brainlib.note_files(root):
        if p.stem in brainlib.SPECIAL:
            continue
        meta, _ = brainlib.parse_note(p.read_text(encoding="utf-8"))
        notes.append((p.stem, _title_tokens(str(meta.get("title", p.stem)))))
    out = []
    for i, (a, ta) in enumerate(notes):
        for b, tb in notes[i + 1 :]:
            if ta and tb:
                score = len(ta & tb) / len(ta | tb)
                if score >= threshold:
                    out.append((a, b, round(score, 2)))
    return out


def broken_links(root: Path | None = None) -> list[tuple[Path, str]]:
    index = brainlib.note_index(root)
    out = []
    for p in brainlib.note_files(root):
        for link in brainlib.wikilinks(p.read_text(encoding="utf-8")):
            if link.lower() not in index:
                out.append((p, link))
    return out


def report(root: Path | None = None) -> dict:
    base = brainlib.vault(root)
    inbox = sorted(p.stem for p in (base / "inbox").glob("*.md"))
    data = {"inbox": inbox, "duplicates": duplicates(root), "broken_links": broken_links(root)}
    print(f"inbox notes ({len(inbox)}): {', '.join(inbox) or '-'}")
    for a, b, s in data["duplicates"]:
        print(f"possible duplicate: [[{a}]] ~ [[{b}]] (title similarity {s})")
    for p, link in data["broken_links"]:
        print(f"broken link: [[{link}]] in {p.relative_to(base)}")
    return data


def move(note: str, dest: str, author: str, root: Path | None = None) -> Path:
    base = brainlib.vault(root)
    index = brainlib.note_index(root)
    src = index.get(note.lower())
    if src is None:
        raise SystemExit(f"note '{note}' not found")
    if dest.split("/")[0] not in brainlib.PARA[1:]:
        raise SystemExit(f"--to must start with one of {brainlib.PARA[1:]}")
    meta, body = brainlib.parse_note(src.read_text(encoding="utf-8"))
    meta["status"] = "archived" if dest == "archive" else "distilled"
    meta["updated"] = brainlib.today()
    target = base / dest / src.name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(brainlib.dump_note(meta, body), encoding="utf-8")
    if target != src:
        src.unlink()
    brainlib.append_log(
        "brain-refine", author, f"moved [[{src.stem}]] to {dest}/ (status {meta['status']})", root
    )
    return target


def merge(note: str, into: str, author: str, root: Path | None = None) -> Path:
    index = brainlib.note_index(root)
    src, dst = index.get(note.lower()), index.get(into.lower())
    if not src or not dst:
        raise SystemExit("both notes must exist")
    smeta, sbody = brainlib.parse_note(src.read_text(encoding="utf-8"))
    dmeta, dbody = brainlib.parse_note(dst.read_text(encoding="utf-8"))
    for key in ("tags", "requirements", "sources", "authors"):
        merged = list(dict.fromkeys(list(dmeta.get(key, [])) + list(smeta.get(key, []))))
        if merged:
            dmeta[key] = merged
    dmeta["updated"] = brainlib.today()
    sbody = re.sub(r"^# .*\n", "", sbody, count=1)
    dbody = (
        dbody.rstrip() + f"\n\n## Merged from {smeta.get('title', src.stem)}\n\n{sbody.strip()}\n"
    )
    dst.write_text(brainlib.dump_note(dmeta, dbody), encoding="utf-8")
    src.unlink()
    _rewrite_links({src.stem: dst.stem}, root)
    brainlib.append_log("brain-refine", author, f"merged [[{src.stem}]] into [[{dst.stem}]]", root)
    return dst


def _rewrite_links(mapping: dict[str, str], root: Path | None = None) -> int:
    changed = 0
    for p in brainlib.note_files(root):
        text = p.read_text(encoding="utf-8")

        def repl(m):
            name = m.group(1).strip()
            new = mapping.get(name) or mapping.get(name.lower())
            return m.group(0).replace(name, new, 1) if new else m.group(0)

        new_text = brainlib.WIKILINK_RE.sub(repl, text)
        if new_text != text:
            p.write_text(new_text, encoding="utf-8")
            changed += 1
    return changed


def fix_links(author: str, root: Path | None = None) -> list[tuple[Path, str]]:
    index = brainlib.note_index(root)
    by_slug = {brainlib.slugify(k): p.stem for k, p in index.items()}
    mapping = {}
    for _, link in broken_links(root):
        fixed = by_slug.get(brainlib.slugify(link))
        if fixed:
            mapping[link] = fixed
    if mapping:
        _rewrite_links(mapping, root)
        brainlib.append_log("brain-refine", author, f"fixed {len(mapping)} wikilink(s)", root)
    remaining = broken_links(root)
    for p, link in remaining:
        print(f"still broken: [[{link}]] in {p}")
    return remaining


def build_index(root: Path | None = None) -> str:
    base = brainlib.vault(root)
    sections = []
    for folder in brainlib.PARA:
        entries = []
        for p in sorted((base / folder).rglob("*.md")):
            meta, _ = brainlib.parse_note(p.read_text(encoding="utf-8"))
            if meta.get("type") == "requirement":
                continue
            entries.append(f"- [[{p.stem}]] - {meta.get('title', p.stem)}")
        sections.append(f"### {folder}/ ({len(entries)})\n\n" + ("\n".join(entries) or "- (empty)"))
    block = "\n\n".join(sections)
    index_path = base / "index.md"
    text = index_path.read_text(encoding="utf-8")
    if INDEX_START in text and INDEX_END in text:
        head, _, rest = text.partition(INDEX_START)
        _, _, tail = rest.partition(INDEX_END)
        text = f"{head}{INDEX_START}\n{block}\n{INDEX_END}{tail}"
        index_path.write_text(text, encoding="utf-8")
    return block


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--vault", type=Path, default=None)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("report")
    m = sub.add_parser("move")
    m.add_argument("note")
    m.add_argument("--to", required=True)
    m.add_argument("--author", required=True)
    g = sub.add_parser("merge")
    g.add_argument("note")
    g.add_argument("--into", required=True)
    g.add_argument("--author", required=True)
    f = sub.add_parser("fix-links")
    f.add_argument("--author", required=True)
    sub.add_parser("index")
    a = ap.parse_args()
    if a.cmd == "report":
        report(a.vault)
    elif a.cmd == "move":
        print(f"moved to {move(a.note, a.to, a.author, a.vault)}")
        build_index(a.vault)
    elif a.cmd == "merge":
        print(f"merged into {merge(a.note, a.into, a.author, a.vault)}")
        build_index(a.vault)
    elif a.cmd == "fix-links":
        return 1 if fix_links(a.author, a.vault) else 0
    elif a.cmd == "index":
        build_index(a.vault)
        print("index.md regenerated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
