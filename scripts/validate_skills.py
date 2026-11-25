"""Validate every skills/*/SKILL.md (CI step; SRS 6.1, 6.2).

Checks: YAML frontmatter present; ``name`` matches the folder and the Agent Skills naming
rule; ``description`` present and <= 1024 chars; no angle brackets in name/description;
every relative Markdown link resolves; at least one link to a *distilled* brain note.
Exit code 1 on any failure.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import brainlib  # noqa: E402

ROOT = brainlib.ROOT
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
LINK_RE = re.compile(r"\]\(([^)\s]+)\)")
REQUIRED_SKILLS = {
    "video-to-playlist",
    "local-check",
    "brain-ingest",
    "brain-refine",
    "brain-query",
}


def _frontmatter(text: str) -> dict | None:
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---", 4)
    if end == -1:
        return None
    try:
        import yaml

        data = yaml.safe_load(text[4:end])
        return data if isinstance(data, dict) else None
    except ImportError:  # pragma: no cover - fallback without PyYAML
        meta, _ = brainlib.parse_note(text)
        return meta


def validate_skill(folder: Path) -> list[str]:
    errors: list[str] = []
    skill_md = folder / "SKILL.md"
    if not skill_md.exists():
        return [f"{folder.name}: missing SKILL.md"]
    text = skill_md.read_text(encoding="utf-8")
    meta = _frontmatter(text)
    if meta is None:
        return [f"{folder.name}: SKILL.md has no valid YAML frontmatter"]
    name = str(meta.get("name", ""))
    desc = str(meta.get("description", ""))
    if not name:
        errors.append(f"{folder.name}: frontmatter 'name' missing")
    elif name != folder.name:
        errors.append(f"{folder.name}: name '{name}' does not match folder")
    elif not NAME_RE.match(name) or len(name) > 64:
        errors.append(f"{folder.name}: name must be lowercase letters/digits/hyphens, <= 64 chars")
    if not desc.strip():
        errors.append(f"{folder.name}: frontmatter 'description' missing")
    elif len(desc) > 1024:
        errors.append(f"{folder.name}: description longer than 1024 characters")
    if "<" in name + desc or ">" in name + desc:
        errors.append(f"{folder.name}: angle brackets are not allowed in name/description")
    unknown = set(meta) - {
        "name",
        "description",
        "license",
        "metadata",
        "allowed-tools",
        "compatibility",
    }
    if unknown:
        errors.append(f"{folder.name}: unknown frontmatter keys {sorted(unknown)}")

    brain_links = 0
    for target in LINK_RE.findall(text):
        if re.match(r"^[a-z]+://", target) or target.startswith("#"):
            continue
        path = (folder / target.split("#")[0]).resolve()
        if not path.exists():
            errors.append(f"{folder.name}: broken link '{target}'")
            continue
        if "brain" in path.parts and path.suffix == ".md":
            note_meta, _ = brainlib.parse_note(path.read_text(encoding="utf-8"))
            if note_meta.get("status") == "distilled":
                brain_links += 1
    if brain_links == 0:
        errors.append(f"{folder.name}: must reference at least one distilled brain note (SRS 6.1)")
    return errors


def main() -> int:
    skills_dir = ROOT / "skills"
    folders = sorted(p for p in skills_dir.iterdir() if p.is_dir())
    errors: list[str] = []
    missing = REQUIRED_SKILLS - {f.name for f in folders}
    errors += [f"required skill '{m}' is missing" for m in sorted(missing)]
    for folder in folders:
        errors += validate_skill(folder)
    for e in errors:
        print(f"ERROR {e}")
    print(f"validated {len(folders)} skill(s): {'FAIL' if errors else 'OK'}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
