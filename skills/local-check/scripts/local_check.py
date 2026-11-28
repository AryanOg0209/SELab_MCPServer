"""local-check (SK-2): build, test, start the server over stdio, call one read-only tool.

Prints PASS/FAIL per step and exits non-zero if any step fails.
Run from the repository root:  python skills/local-check/scripts/local_check.py
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
EXPECTED_TOOLS = {
    "get_video_details",
    "find_similar_videos",
    "find_similar_channels",
    "recommend_videos",
    "analyze_engagement",
    "propose_playlist",
    "create_playlist",
    "auth_start",
    "get_server_status",
}
EXPECTED_RESOURCES = {"skill://video-to-playlist", "skill://local-check"}


def step_build() -> tuple[bool, str]:
    with tempfile.TemporaryDirectory(prefix="yt-mcp-dist-") as directory:
        command = [sys.executable, "-m", "build", "--no-isolation", "--outdir", directory]
        proc = subprocess.run(command, capture_output=True, text=True, cwd=ROOT)
        if proc.returncode:
            lines = (proc.stderr or proc.stdout).strip().splitlines()
            return False, lines[-1] if lines else "package build failed"
        output = Path(directory)
        if not any(output.glob("*.tar.gz")) or not any(output.glob("*.whl")):
            return False, "build did not produce a source distribution and wheel"
    return True, "source distribution and wheel built"


def step_tests() -> tuple[bool, str]:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    lines = [ln for ln in proc.stdout.strip().splitlines() if ln.strip()]
    summary = lines[-1] if lines else "no output"
    summary = re.sub(r"=+", "", summary).strip()
    return proc.returncode == 0, summary


async def _server_steps(live: bool, video: str) -> list[tuple[str, bool, str]]:
    from mcp import Client, StdioServerParameters

    env = dict(os.environ)
    env["YT_MCP_MODE"] = "live" if live else "replay"
    env.setdefault("YT_MCP_DATA_DIR", tempfile.mkdtemp(prefix="yt-mcp-check-"))
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "yt_mcp"], env=env, cwd=str(ROOT)
    )
    results: list[tuple[str, bool, str]] = []
    try:
        async with Client(params, read_timeout_seconds=30) as client:
            tools = {t.name for t in (await client.list_tools()).tools}
            resources = {str(r.uri) for r in (await client.list_resources()).resources}
            missing = (EXPECTED_TOOLS - tools) | (EXPECTED_RESOURCES - resources)
            results.append(
                (
                    "start_server",
                    not missing,
                    f"{len(tools)} tools, {len(resources)} resources"
                    + (f"; missing {sorted(missing)}" if missing else ""),
                )
            )
            res = await client.call_tool("get_video_details", {"video": video})
            payload = res.structured_content or json.loads(res.content[0].text)
            ok = bool(payload.get("ok")) and not res.is_error
            detail = (
                f'{video}: "{payload.get("title", "")[:40]}" ({payload.get("duration_minutes")} min)'
                if ok
                else f"{payload.get('error', {}).get('code')}: {payload.get('error', {}).get('message')}"
            )
            results.append(("read_only_call", ok, detail))
    except Exception as exc:  # report, do not crash
        if not results:
            results.append(("start_server", False, f"{type(exc).__name__}: {exc}"))
        results.append(("read_only_call", False, "not run (server did not start)"))
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-tests", action="store_true")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--video", default="pyBasics001")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    rows: list[tuple[str, bool | None, str]] = []
    ok, detail = step_build()
    rows.append(("build", ok, detail))
    if args.skip_tests:
        rows.append(("tests", None, "skipped (--skip-tests)"))
    else:
        rows.append(("tests", *step_tests()))
    rows.extend(asyncio.run(_server_steps(args.live, args.video)))

    overall = all(r[1] is not False for r in rows)
    if args.json:
        print(
            json.dumps(
                {
                    "steps": [{"step": s, "result": r, "detail": d} for s, r, d in rows],
                    "overall": overall,
                },
                indent=1,
            )
        )
    else:
        print(f"{'STEP':<17} {'RESULT':<7} DETAIL")
        for step, result, detail in rows:
            label = "SKIP" if result is None else ("PASS" if result else "FAIL")
            print(f"{step:<17} {label:<7} {detail}")
        print(f"{'OVERALL':<17} {'PASS' if overall else 'FAIL'}")
    return 0 if overall else 1


if __name__ == "__main__":
    sys.exit(main())
