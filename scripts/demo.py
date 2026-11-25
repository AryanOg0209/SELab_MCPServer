"""Narrated terminal demo of FR-1..FR-5 over the real stdio MCP transport.

Acts like an AI client: launches `python -m yt_mcp`, calls the tools, prints readable output.
Default is replay mode (synthetic fixtures, no quota). Use --live for the real API
(needs YT_MCP_API_KEY, and YT_MCP_CLIENT_SECRETS plus a prior auth_start for FR-3..FR-5).

    python scripts/demo.py                       # replay, non-interactive
    python scripts/demo.py --interactive         # pause between steps, ask yes/no before create
    python scripts/demo.py --live --video <id> --channel @handle --topic "..."
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import tempfile

from mcp import Client, StdioServerParameters

BOLD, DIM, GREEN, RED, CYAN, END = (
    "\033[1m",
    "\033[2m",
    "\033[32m",
    "\033[31m",
    "\033[36m",
    "\033[0m",
)


def title(text: str) -> None:
    print(f"\n{BOLD}{CYAN}=== {text} ==={END}")


def say(text: str) -> None:
    print(f"{DIM}{text}{END}")


class Demo:
    def __init__(self, client: Client, interactive: bool):
        self.c = client
        self.interactive = interactive

    async def call(self, tool: str, args: dict | None = None) -> dict:
        print(f"{BOLD}> {tool}{END}({json.dumps(args or {})})")
        res = await self.c.call_tool(tool, args or {})
        out = res.structured_content or json.loads(res.content[0].text)
        if not out.get("ok"):
            e = out["error"]
            print(f"  {RED}{e['code']}{END}: {e['message']}\n  next: {e['next_action']}")
        return out

    def pause(self) -> None:
        if self.interactive:
            input(f"{DIM}[enter to continue]{END}")

    def ask(self, question: str, default: bool) -> bool:
        if not self.interactive:
            print(f"{question} -> {'yes' if default else 'no'} (scripted)")
            return default
        return input(f"{question} [y/N] ").strip().lower() in ("y", "yes")


async def run(a) -> None:
    env = dict(os.environ)
    env["YT_MCP_MODE"] = "live" if a.live else "replay"
    if not a.live:
        env["YT_MCP_DATA_DIR"] = tempfile.mkdtemp(prefix="yt-mcp-demo-")
    params = StdioServerParameters(command=sys.executable, args=["-m", "yt_mcp"], env=env)
    async with Client(params, read_timeout_seconds=60) as client:
        d = Demo(client, a.interactive)

        title("0. Server status")
        s = await d.call("get_server_status")
        q = s["quota"]
        print(
            f"  mode={s['provider_mode']}  signed_in={s['auth']['authorized']}  "
            f"units available={q['units']['available_for_requests']}  "
            f"search calls available={q['search_calls']['available_for_requests']}"
        )
        d.pause()

        title("1. Video details (summary basis = official metadata only)")
        v = await d.call("get_video_details", {"video": a.video})
        if v.get("ok"):
            print(
                f"  {v['title']}  |  {v['channel_title']}  |  {v['duration_minutes']} min  |  {v['category']}"
            )
            print(f"  tags: {', '.join(v['tags'][:6]) or '(none)'}")
            say(f"  {v['summary_basis']}")
        d.pause()

        title("2. FR-1 similar videos (local TF-IDF + cosine + weighted scoring)")
        r = await d.call("find_similar_videos", {"video": a.video, "max_results": 5})
        if r.get("ok"):
            say(f"  search query used: '{r['search_query_used']}'   excluded: {r['excluded']}")
            for x in r["results"]:
                print(f"  {x['similarity']:.3f}  {x['title'][:60]}")
                print(f"         {DIM}{'; '.join(x['why_similar'][:2])}{END}")
            say(f"  {r['score_label']}")
        d.pause()

        title("3. FR-2 similar channels")
        r = await d.call("find_similar_channels", {"channel": a.channel, "max_results": 3})
        if r.get("ok"):
            src = r["source"]
            print(f"  source: {src['title']} (stats hidden: {src['statistics_hidden']})")
            for x in r["results"]:
                print(
                    f"  {x['similarity']:.3f}  {x['title']}  {DIM}{'; '.join(x['why_similar'][:2])}{END}"
                )
        d.pause()

        title("4. FR-3 recommendations from likes, subscriptions, playlists (OAuth)")
        r = await d.call("recommend_videos", {"max_results": 5})
        if r.get("ok") and r.get("status") == "ok":
            print(f"  interests: {', '.join(r['interest_profile']['top_terms'])}")
            for x in r["recommendations"]:
                print(f"  {x['relevance']:.3f}  {x['title'][:60]}")
                print(f"         {DIM}{'; '.join(x['why_recommended'][:2])}{END}")
            say(f"  {r['notice']}")
        d.pause()

        title("5. FR-4 engagement analysis (OAuth)")
        r = await d.call("analyze_engagement", {"period_days": 90})
        if r.get("ok") and r.get("status") == "ok":
            print(
                "  top channels:  "
                + ", ".join(
                    f"{i['channel']} ({i['videos']})" for i in r["top_channels"]["items"][:3]
                )
            )
            print(
                "  top categories: "
                + ", ".join(
                    f"{i['category']} ({i['videos']})" for i in r["top_categories"]["items"][:3]
                )
            )
            dp = r["duration_preferences"]
            print(
                f"  durations: median {dp.get('median_minutes')} min, preferred {dp.get('preferred_bucket')}"
            )
            pc = r["trends"]["period_comparison"]
            print(
                f"  new subscriptions last {pc['period_days']}d: {pc['new_subscriptions']['current_period']['count']} "
                f"(previous: {pc['new_subscriptions']['previous_period']['count']})"
            )
            say(f"  {r['notice']}")
        d.pause()

        title(f"6. FR-5 propose: '{a.topic}', {a.minutes} min, no video over {a.max_video} min")
        p = await d.call(
            "propose_playlist",
            {"topic": a.topic, "total_minutes": a.minutes, "max_video_minutes": a.max_video},
        )
        if not p.get("ok"):
            return
        for x in p["videos"]:
            print(
                f"  {x['position']}. {x['title'][:55]:<55} {x['duration']:>8}  rel {x['topic_relevance']}"
            )
        print(
            f"  total {p['total_duration']} ({p['total_minutes']} min)  privacy={p['privacy']}  "
            f"unmet={p['unmet_constraints'] or 'none'}"
        )
        say(f"  nothing written: {p['nothing_written']}   excluded: {p['excluded_candidates']}")
        d.pause()

        title("7. Confirmation gate")
        say("  Attempt without the user's yes:")
        await d.call(
            "create_playlist",
            {"proposal_id": p["proposal_id"], "proposal_hash": p["proposal_hash"]},
        )
        if d.ask(
            f"  Create this {p['privacy']} playlist with {p['video_count']} videos ({p['total_minutes']} min)?",
            True,
        ):
            args = {
                "proposal_id": p["proposal_id"],
                "proposal_hash": p["proposal_hash"],
                "confirmed": True,
            }
            c = await d.call("create_playlist", args)
            if c.get("ok"):
                print(
                    f"  {GREEN}{c['status']}{END}: {c['playlist_url']}  added {c['added_count']}/{c['requested_count']}"
                )
                say("  Retrying the same approved proposal:")
                c2 = await d.call("create_playlist", args)
                if c2.get("ok"):
                    print(
                        f"  already_created={c2['already_created']}  same playlist={c2['playlist_id'] == c['playlist_id']}"
                    )
        else:
            print("  User said no - nothing created.")

        if not a.live:
            title("8. Safety: hostile video title")
            h = await d.call("get_video_details", {"video": "pyInject001"})
            print(f"  title: {h.get('title')}")
            say(
                "  The server treats this as data; create_playlist still requires confirmed=true from the user."
            )

        title("Demo complete")


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--interactive", action="store_true")
    ap.add_argument("--video", default="pyDecorat01")
    ap.add_argument("--channel", default="@pythontutorhub")
    ap.add_argument("--topic", default="python beginners")
    ap.add_argument("--minutes", type=int, default=60)
    ap.add_argument("--max-video", type=int, default=20)
    asyncio.run(run(ap.parse_args()))


if __name__ == "__main__":
    main()
