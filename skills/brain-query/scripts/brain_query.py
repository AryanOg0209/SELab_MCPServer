"""brain-query (SK-5): rank second-brain notes for a question and print citations.

python skills/brain-query/scripts/brain_query.py "question text" [--top 5] [--json] [--no-log]
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

import brainlib  # noqa: E402

STOP = set(
    [
        "the",
        "a",
        "an",
        "and",
        "or",
        "of",
        "to",
        "in",
        "for",
        "is",
        "are",
        "was",
        "why",
        "what",
        "how",
        "when",
        "which",
        "does",
        "do",
        "on",
        "with",
        "by",
        "it",
        "this",
        "that",
        "be",
        "can",
        "t",
        "we",
        "get",
        "from",
        "our",
        "us",
        "you",
    ]
)


def tokens(text: str) -> list[str]:
    return [
        t for t in re.findall(r"[a-z0-9][a-z0-9.]*[a-z0-9]|[a-z0-9]", text.lower()) if t not in STOP
    ]


def query(question: str, top: int = 5, root: Path | None = None) -> list[dict]:
    q = tokens(question)
    if not q:
        return []
    docs = []
    for p in brainlib.note_files(root):
        if p.stem in brainlib.SPECIAL:
            continue
        text = p.read_text(encoding="utf-8")
        meta, body = brainlib.parse_note(text)
        docs.append(
            (
                p,
                meta,
                body,
                Counter(tokens(body)),
                set(tokens(str(meta.get("title", ""))))
                | set(
                    tokens(
                        " ".join(meta.get("tags", []) if isinstance(meta.get("tags"), list) else [])
                    )
                ),
            )
        )
    n = len(docs)
    df = Counter()
    for _, _, _, counts, head in docs:
        df.update(set(counts) | head)
    results = []
    for p, meta, body, counts, head in docs:
        score = 0.0
        for t in set(q):
            idf = math.log((1 + n) / (1 + df[t])) + 1
            score += idf * (math.log1p(counts[t]) + (2.0 if t in head else 0.0))
        if score <= 0:
            continue
        lines = body.splitlines()
        offset = len(p.read_text(encoding="utf-8").splitlines()) - len(lines)
        hits = []
        for i, line in enumerate(lines):
            lt = set(tokens(line))
            overlap = len(lt & set(q))
            if overlap and line.strip() and not line.startswith("#"):
                hits.append((overlap, i + 1 + offset, line.strip()))
        hits.sort(key=lambda h: (-h[0], h[1]))
        base = brainlib.vault(root)
        results.append(
            {
                "note": f"[[{p.stem}]]",
                "path": str(p.relative_to(base.parent))
                if p.is_relative_to(base.parent)
                else str(p),
                "title": meta.get("title", p.stem),
                "status": meta.get("status"),
                "score": round(score, 3),
                "citations": [{"line": ln, "text": tx[:200]} for _, ln, tx in hits[:3]],
            }
        )
    results.sort(key=lambda r: (-r["score"], r["note"]))
    return results[:top]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("question")
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--no-log", action="store_true")
    ap.add_argument("--author", default="brain-query")
    ap.add_argument("--vault", type=Path, default=None)
    a = ap.parse_args()
    results = query(a.question, a.top, a.vault)
    if a.json:
        print(json.dumps(results, indent=1))
    else:
        if not results:
            print("No matching notes. The second brain does not cover this; consider brain-ingest.")
        for r in results:
            print(f"{r['note']}  ({r['path']}, score {r['score']}, {r['status']})")
            for c in r["citations"]:
                print(f"    L{c['line']}: {c['text']}")
    if not a.no_log:
        brainlib.append_log(
            "brain-query",
            a.author,
            f'"{a.question[:80]}" -> ' + (", ".join(r["note"] for r in results) or "no match"),
            a.vault,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
