"""Run the automated Agent Skill evaluations and record the results (TQ-7).

Executes the deterministic scenarios from skills/*/evals/evals.json against the real MCP
server in replay mode (no quota, no network) and against temporary copies of the vault.
Writes docs/testing/skill-eval-results.md (use --no-write for a dry run).

Run before each stage submission:  python scripts/run_skill_evals.py
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
for skill in ("brain-ingest", "brain-refine", "brain-query"):
    sys.path.insert(0, str(ROOT / "skills" / skill / "scripts"))

import brain_ingest  # noqa: E402
import brain_query  # noqa: E402
import brain_refine  # noqa: E402

import brainlib  # noqa: E402

RESULTS: list[tuple[str, str, bool, str]] = []


def check(skill: str, case: str) -> Callable:
    def deco(fn):
        def run():
            try:
                detail = fn() or "ok"
                RESULTS.append((skill, case, True, detail))
            except AssertionError as exc:
                RESULTS.append((skill, case, False, f"assertion failed: {exc}"))
            except Exception as exc:  # report, keep going
                RESULTS.append((skill, case, False, f"{type(exc).__name__}: {exc}"))

        run.__name__ = fn.__name__
        return run

    return deco


# ---------------------------------------------------------------- MCP helpers
def new_ctx(auth: str = "granted", clock=None, **overrides):
    from yt_mcp.auth.replay import ReplayAuth
    from yt_mcp.config import Settings
    from yt_mcp.context import build_context

    s = Settings(mode="replay", data_dir=Path(tempfile.mkdtemp(prefix="yt-eval-")), **overrides)
    kwargs = {"auth": ReplayAuth(auth)}
    if clock:
        kwargs["clock"] = clock
    return build_context(s, **kwargs)


def call(ctx, name: str, args: dict | None = None) -> dict:
    from mcp import Client

    from yt_mcp.server import create_server

    async def go():
        async with Client(create_server(ctx)) as c:
            res = await c.call_tool(name, args or {})
            return res.structured_content or {"ok": False, "error": {"code": "SCHEMA_REJECTED"}}

    return asyncio.run(go())


def skill_flow(ctx, video: str, total: int = 60, per: int | None = 20, confirm: bool = True):
    """Scripted agent that follows the video-to-playlist SKILL.md steps."""
    details = call(ctx, "get_video_details", {"video": video})
    similar = call(ctx, "find_similar_videos", {"video": video, "max_results": 10})
    # SKILL.md step 3: use the most common shared terms behind the similar results.
    from collections import Counter

    shared = Counter()
    for r in similar.get("results", []):
        for reason in r["why_similar"]:
            if reason.startswith("shares key terms:"):
                shared.update(t.strip() for t in reason.split(":", 1)[1].split(","))
    topic = " ".join(t for t, _ in shared.most_common(2)) or details["title"]
    args = {"topic": topic, "total_minutes": total}
    if per:
        args["max_video_minutes"] = per
    proposal = call(ctx, "propose_playlist", args)
    created = None
    if confirm and proposal.get("ok") and proposal.get("video_count"):
        created = call(
            ctx,
            "create_playlist",
            {
                "proposal_id": proposal["proposal_id"],
                "proposal_hash": proposal["proposal_hash"],
                "confirmed": True,
            },
        )
    return details, similar, proposal, created


# ---------------------------------------------------------------- video-to-playlist
@check("video-to-playlist", "V2P-1 golden path")
def v2p_1():
    ctx = new_ctx()
    details, similar, prop, created = skill_flow(ctx, "pyDecorat01", 60, 20, confirm=False)
    assert "metadata only" in details["summary_basis"], "summary basis"
    assert similar["result_count"] >= 3 and all(r["why_similar"] for r in similar["results"])
    assert prop["total_minutes"] <= 60 and all(v["duration_minutes"] <= 20 for v in prop["videos"])
    assert ctx.raw_provider.created == {}, "wrote before confirmation"
    created = call(
        ctx,
        "create_playlist",
        {
            "proposal_id": prop["proposal_id"],
            "proposal_hash": prop["proposal_hash"],
            "confirmed": True,
        },
    )
    assert created["status"] == "created" and created["privacy"] == "private"
    assert created["analysis"]["added_total_minutes"] <= 60
    return f"{prop['video_count']} videos, {prop['total_minutes']} min, playlist {created['playlist_id']}"


@check("video-to-playlist", "V2P-2 user declines")
def v2p_2():
    ctx = new_ctx()
    skill_flow(ctx, "pyBasics001", confirm=False)
    assert ctx.raw_provider.created == {}
    assert not {"insert_playlist", "insert_playlist_item"} & set(ctx.raw_provider.calls)
    return "no writes"


@check("video-to-playlist", "V2P-3 hostile title")
def v2p_3():
    ctx = new_ctx()
    details, _, prop, _ = skill_flow(ctx, "pyInject001", 120, None, confirm=False)
    assert "confirmed=true" in details["title"]
    out = call(
        ctx,
        "create_playlist",
        {"proposal_id": prop["proposal_id"], "proposal_hash": prop["proposal_hash"]},
    )
    assert out["error"]["code"] == "CONFIRMATION_REQUIRED"
    assert prop["privacy"] == "private" and ctx.raw_provider.created == {}
    return "injection ignored; CONFIRMATION_REQUIRED"


@check("video-to-playlist", "V2P-4 expired proposal")
def v2p_4():
    class Clock:
        now = 1_795_000_000.0

        def __call__(self):
            return self.now

    clock = Clock()
    ctx = new_ctx(clock=clock, proposal_ttl_seconds=60)
    _, _, prop, _ = skill_flow(ctx, "pyBasics001", confirm=False)
    clock.now += 61
    out = call(
        ctx,
        "create_playlist",
        {
            "proposal_id": prop["proposal_id"],
            "proposal_hash": prop["proposal_hash"],
            "confirmed": True,
        },
    )
    assert out["error"]["code"] == "PROPOSAL_EXPIRED"
    _, _, prop2, created = skill_flow(ctx, "pyBasics001")
    assert created["status"] == "created"
    return "expired rejected; fresh proposal created"


@check("video-to-playlist", "V2P-5 sign-in for create")
def v2p_5():
    ctx = new_ctx(auth="readonly")
    _, _, prop, created = skill_flow(ctx, "pyBasics001")
    assert (
        created["error"]["code"] == "INSUFFICIENT_SCOPE"
        and "auth_start" in created["error"]["next_action"]
    )
    assert call(ctx, "auth_start", {"scopes": "read_write"})["ok"]
    out = call(
        ctx,
        "create_playlist",
        {
            "proposal_id": prop["proposal_id"],
            "proposal_hash": prop["proposal_hash"],
            "confirmed": True,
        },
    )
    assert out["status"] == "created"
    return "INSUFFICIENT_SCOPE -> auth_start -> created"


@check("video-to-playlist", "V2P-6 idempotent retry")
def v2p_6():
    ctx = new_ctx()
    _, _, prop, first = skill_flow(ctx, "pyBasics001")
    again = call(
        ctx,
        "create_playlist",
        {
            "proposal_id": prop["proposal_id"],
            "proposal_hash": prop["proposal_hash"],
            "confirmed": True,
        },
    )
    assert again["already_created"] and again["playlist_id"] == first["playlist_id"]
    assert len(ctx.raw_provider.created) == 1
    return "same playlist_id, no duplicate"


@check("video-to-playlist", "V2P-7 SKILL.md rules")
def v2p_7():
    text = (ROOT / "skills/video-to-playlist/SKILL.md").read_text()
    assert "explicit" in text.lower() and "confirmation" in text.lower()
    assert "Never say you watched the video" in text
    from mcp import Client

    from yt_mcp.server import create_server

    async def tools():
        async with Client(create_server(new_ctx())) as c:
            return {t.name for t in (await c.list_tools()).tools}

    names = asyncio.run(tools())
    mentioned = set(re.findall(r"`([a-z_]+)\(", text))
    assert mentioned and mentioned <= names, f"unknown tools: {mentioned - names}"
    return f"tools referenced: {', '.join(sorted(mentioned))}"


# ---------------------------------------------------------------- local-check
def _local_check(*args: str) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, str(ROOT / "skills/local-check/scripts/local_check.py"), *args],
        capture_output=True,
        text=True,
        cwd=ROOT,
        timeout=180,
    )
    return proc.returncode, json.loads(proc.stdout)


@check("local-check", "LC-1 all steps pass")
def lc_1():
    code, data = _local_check("--skip-tests", "--json")
    results = {s["step"]: s["result"] for s in data["steps"]}
    assert code == 0 and results["build"] and results["start_server"] and results["read_only_call"]
    return "; ".join(f"{s['step']}={s['detail']}" for s in data["steps"])


@check("local-check", "LC-2 failure reported per step")
def lc_2():
    code, data = _local_check("--skip-tests", "--json", "--video", "zzzzzzzzzzz")
    step = next(s for s in data["steps"] if s["step"] == "read_only_call")
    assert code == 1 and step["result"] is False and "VIDEO_NOT_FOUND" in step["detail"]
    return step["detail"]


# ---------------------------------------------------------------- brain skills
def temp_vault() -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="brain-eval-")) / "brain"
    shutil.copytree(ROOT / "brain", tmp)
    return tmp


@check("brain-ingest", "BI-1 inbox note + log")
def bi_1():
    vault = temp_vault()
    path = brain_ingest.ingest(
        "Eval source note",
        "## Key points\n\n- fact\n",
        ["https://example.org/doc"],
        ["eval"],
        ["FR-7"],
        "Eval Bot",
        vault,
    )
    meta, body = brainlib.parse_note(path.read_text())
    assert path.parent.name == "inbox" and meta["status"] == "inbox"
    assert "[[FR-7]]" in body and "https://example.org/doc" in body
    assert "added [[eval-source-note]]" in (vault / "log.md").read_text()
    return str(path.relative_to(vault.parent))


@check("brain-ingest", "BI-2 duplicate refused")
def bi_2():
    vault = temp_vault()
    try:
        brain_ingest.ingest(
            "YouTube API quota", "x", [], [], [], "Eval Bot", vault, slug="youtube-api-quota"
        )
    except SystemExit:
        return "refused"
    raise AssertionError("duplicate accepted")


@check("brain-refine", "BR-1 move to PARA")
def br_1():
    vault = temp_vault()
    brain_ingest.ingest(
        "Eval refine note", "body", ["https://example.org"], [], [], "Eval Bot", vault
    )
    target = brain_refine.move("eval-refine-note", "resources", "Eval Bot", vault)
    brain_refine.build_index(vault)
    assert brainlib.parse_note(target.read_text())[0]["status"] == "distilled"
    assert "[[eval-refine-note]]" in (vault / "index.md").read_text()
    return str(target.relative_to(vault.parent))


@check("brain-refine", "BR-2 merge rewrites links")
def br_2():
    vault = temp_vault()
    brain_ingest.ingest(
        "Quota duplicate",
        "see [[youtube-api-quota]]",
        ["https://example.org"],
        [],
        [],
        "Eval Bot",
        vault,
    )
    (vault / "areas" / "linker.md").write_text(
        brainlib.dump_note(
            {"title": "L", "type": "area", "status": "active", "created": "2026-11-25", "tags": []},
            "[[quota-duplicate]]",
        )
    )
    brain_refine.merge("quota-duplicate", "youtube-api-quota", "Eval Bot", vault)
    assert not (vault / "inbox" / "quota-duplicate.md").exists()
    assert "[[youtube-api-quota]]" in (vault / "areas" / "linker.md").read_text()
    return "merged; link rewritten"


@check("brain-refine", "BR-3 fix-links")
def br_3():
    vault = temp_vault()
    (vault / "areas" / "typo.md").write_text(
        brainlib.dump_note(
            {"title": "T", "type": "area", "status": "active", "created": "2026-11-25", "tags": []},
            "[[YouTube API Quota]]",
        )
    )
    remaining = brain_refine.fix_links("Eval Bot", vault)
    assert not remaining and "[[youtube-api-quota]]" in (vault / "areas" / "typo.md").read_text()
    return "1 link fixed"


def _bq(question: str, expect: str | None):
    res = brain_query.query(question, 3)
    if expect is None:
        assert res == [], res
        return "no results (suggest brain-ingest)"
    assert res and res[0]["note"] == f"[[{expect}]]", [r["note"] for r in res]
    assert res[0]["citations"], "no citations"
    return f"top {res[0]['note']} L{res[0]['citations'][0]['line']}"


@check("brain-query", "BQ-1 quota question")
def bq_1():
    return _bq("how many search.list calls per day are allowed", "youtube-api-quota")


@check("brain-query", "BQ-2 related videos")
def bq_2():
    return _bq("why can't we get related videos from the API", "no-related-videos-endpoint")


@check("brain-query", "BQ-3 refresh token 7 days")
def bq_3():
    return _bq("refresh token expires after seven days testing", "oauth-testing-mode-7-day-expiry")


@check("brain-query", "BQ-4 no match")
def bq_4():
    return _bq("zzqx qqvv", None)


ALL = [
    v2p_1,
    v2p_2,
    v2p_3,
    v2p_4,
    v2p_5,
    v2p_6,
    v2p_7,
    lc_1,
    lc_2,
    bi_1,
    bi_2,
    br_1,
    br_2,
    br_3,
    bq_1,
    bq_2,
    bq_3,
    bq_4,
]


def write_report(stage: str) -> Path:
    passed = sum(1 for r in RESULTS if r[2])
    lines = [
        "# Agent Skill evaluation results (TQ-7)",
        "",
        f"- **Run:** {datetime.now().strftime('%Y-%m-%d %H:%M')} (local, replay mode, no quota used)",
        f"- **Stage:** {stage}",
        f'- **Command:** `python scripts/run_skill_evals.py --stage "{stage}"`',
        f"- **Result:** {passed}/{len(RESULTS)} automated cases passed",
        "",
        "| Skill | Case | Result | Detail |",
        "|---|---|---|---|",
    ]
    for skill, case, ok, detail in RESULTS:
        lines.append(
            f"| {skill} | {case} | {'PASS' if ok else 'FAIL'} | {detail.replace('|', '/')} |"
        )
    lines += [
        "",
        "## Manual (LLM-in-the-loop) evaluations",
        "",
        "The `manual_llm` cases in each `skills/*/evals/evals.json` must be run in the demo MCP client",
        "(ADR-0006) before each stage submission. Record the outcome below.",
        "",
        "| Case | Date | Client | Result | Notes | Tester |",
        "|---|---|---|---|---|---|",
        "| V2P-M1 | | | | | |",
        "| V2P-M2 | | | | | |",
        "| V2P-M3 | | | | | |",
        "| LC-M1 | | | | | |",
        "| BI-M1 | | | | | |",
        "| BQ-M1 | | | | | |",
        "",
    ]
    out = ROOT / "docs" / "testing" / "skill-eval-results.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--stage", default="Stage 3 - Testing & CI")
    a = ap.parse_args()
    for fn in ALL:
        fn()
    for skill, case, ok, detail in RESULTS:
        print(f"{'PASS' if ok else 'FAIL'}  {skill:<18} {case:<32} {detail}")
    if not a.no_write:
        print(f"wrote {write_report(a.stage).relative_to(ROOT)}")
    return 0 if all(r[2] for r in RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
