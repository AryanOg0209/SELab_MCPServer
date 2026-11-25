"""Shared helpers for the second-brain skills and validator (SK-3, SK-4, SK-5, SRS 6.2).

Notes are Markdown files with a small YAML frontmatter block:

    ---
    title: YouTube API quota
    type: research
    status: distilled
    created: 2026-11-25
    updated: 2026-11-25
    authors: [Aryan Malik]
    tags: [youtube-api, quota]
    requirements: [FR-7, NFR-2]
    sources: [https://developers.google.com/youtube/v3/determine_quota_cost]
    ai_assisted: true
    ---

Only ``key: value`` and ``key: [a, b]`` forms are used so the parser stays tiny and
dependency-free.
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VAULT = ROOT / "brain"
PARA = ("inbox", "projects", "areas", "resources", "archive")
SPECIAL = ("index", "log")
WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")
NOTE_TYPES = {"research", "project", "area", "requirement", "session", "decision", "index", "log"}
STATUSES = {"inbox", "distilled", "active", "archived"}
REQUIRED_KEYS = ("title", "type", "status", "created", "tags")


def vault(path: Path | None = None) -> Path:
    return Path(path) if path else VAULT


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:80] or "note"


def _parse_value(raw: str):
    raw = raw.strip()
    if raw.startswith("[") and raw.endswith("]"):
        inner = raw[1:-1].strip()
        return [v.strip().strip("'\"") for v in inner.split(",") if v.strip()] if inner else []
    if raw.lower() in ("true", "false"):
        return raw.lower() == "true"
    return raw.strip("'\"")


def parse_note(text: str) -> tuple[dict, str]:
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---", 4)
    if end == -1:
        return {}, text
    meta: dict = {}
    for line in text[4:end].splitlines():
        if not line.strip() or line.lstrip().startswith("#") or ":" not in line:
            continue
        key, _, value = line.partition(":")
        meta[key.strip()] = _parse_value(value)
    body = text[end + 4 :].lstrip("\n")
    return meta, body


def _format_value(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return "[" + ", ".join(str(v) for v in value) + "]"
    return str(value)


def dump_note(meta: dict, body: str) -> str:
    order = [
        "title",
        "type",
        "status",
        "created",
        "updated",
        "authors",
        "tags",
        "requirements",
        "sources",
        "ai_assisted",
    ]
    keys = [k for k in order if k in meta] + [k for k in meta if k not in order]
    lines = ["---"] + [f"{k}: {_format_value(meta[k])}" for k in keys] + ["---", ""]
    return "\n".join(lines) + body.rstrip() + "\n"


def note_files(root: Path | None = None) -> list[Path]:
    base = vault(root)
    return sorted(
        p
        for p in base.rglob("*.md")
        if "templates" not in p.relative_to(base).parts and ".obsidian" not in p.parts
    )


def note_index(root: Path | None = None) -> dict[str, Path]:
    """Map lower-case note name (file stem) -> path, the way Obsidian resolves wikilinks."""
    return {p.stem.lower(): p for p in note_files(root)}


def wikilinks(text: str) -> list[str]:
    return [m.group(1).strip() for m in WIKILINK_RE.finditer(text)]


def today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def append_log(action: str, author: str, detail: str, root: Path | None = None) -> None:
    log = vault(root) / "log.md"
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    with log.open("a", encoding="utf-8") as fh:
        fh.write(f"- {stamp} | {action} | {author} | {detail}\n")
