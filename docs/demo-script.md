# Stage 4 demo: presentation guide for the TA (15-20 min)

Client: **Claude Desktop** with the `yt-mcp` server in **live** mode (ADR-0006).
Backup: `scripts/run_full_demo.sh --interactive` in Terminal; last resort: replay mode
(`YT_MCP_MODE=replay`, no Google account needed).

## The day before

- [ ] `python skills/local-check/scripts/local_check.py`: all PASS
- [ ] Sign-in fresh (expires 7 days after `scripts/oauth_login.py`); YouTube in the browser is
      switched to the **same channel** the sign-in uses (otherwise private playlists look missing)
- [ ] Delete old test playlists so FR-3 reflects real interests
- [ ] Quota: `get_server_status` shows > 2,000 units and > 10 search calls
- [ ] Rehearse once end to end; keep this file and `docs/traceability.md` open in tabs
- [ ] Optional: `export YT_MCP_MIN_VIDEO_SECONDS=180` in `~/.yt-mcp/env` for cleaner playlists

## Who presents what (suggested)

| Part | Presenter | Time |
|---|---|---|
| 1. Problem, architecture, constraints | Kabir | 2 min |
| 2. Live demo FR-1 ... FR-4 | Kabir / Aryan | 5 min |
| 3. Live demo FR-5 + confirmation gate + skill | Naman | 4 min |
| 4. Engineering evidence (tests, CI, skills, brain) | Aryan | 4 min |
| 5. Traceability walkthrough note -> ADR -> code -> test | Naman | 2 min |
| 6. Questions | all | rest |

## 1. Opening (2 min, slides or README)

- **Problem:** cut algorithmic noise. Find similar content and build playlists under strict
  constraints using objective metadata only.
- **Architecture** (`docs/design/architecture.md`, section 1): the AI client only picks tools; the
  server makes every deterministic decision (validation, ranking, quota, confirmation).
- **Constraints we designed around:** official API only; 10,000 units + 100 searches/day;
  no related-videos endpoint (local TF-IDF ranking); no watch history; only one write path.

## 2. Live demo in Claude Desktop (9 min)

Type each prompt and click **Allow** on each tool call, so the TA sees the tool name and arguments.

| # | Say / type | Point out |
|---|---|---|
| 1 | "What's the YT-MCP server status?" | `provider_mode: live`, signed in, quota estimate, no secrets shown |
| 2 | "Summarise this video from its metadata: <URL>" | summary is from metadata only; no transcript |
| 3 | "Find videos similar to it and explain why." (FR-1) | `why_similar` reasons; source and duplicates excluded; "application-computed, not a YouTube metric" |
| 4 | "Which channels are similar to @<handle>?" (FR-2) | reasons; works when subscriber counts are hidden |
| 5 | "Recommend videos based on my YouTube account." (FR-3) | built from likes, subscriptions and playlists; "not watch history" |
| 6 | "Analyse my likes, subscriptions and playlists over 90 days." (FR-4) | app-computed vs reported-by-YouTube labels; trends |
| 7 | "Make a 30-minute playlist on <topic>, no video over 10 minutes." (FR-5) | proposal: total <= 30, each <= 10, private, unmet constraints, `nothing_written: true` |
| 8 | Answer **"no"** | nothing created (NFR-3) |
| 9 | "OK, yes, create it." | created; **open YouTube -> You -> Playlists** to show the private playlist live |
| 10 | "Create that same playlist again." | `already_created: true`, no duplicate (FR-5.6) |
| 11 | "Use the video-to-playlist skill on <URL>." (SK-1) | the skill runs all steps and asks for confirmation |

**Proof it is real:** show the playlist on YouTube, and in Google Cloud Console ->
*APIs & Services -> YouTube Data API v3 -> Metrics* show the request count rising.

## 3. Engineering evidence (4 min, terminal + GitHub)

```bash
pytest -q                                          # 214 tests, ~2 s, no network
python skills/local-check/scripts/local_check.py   # SK-2: PASS per step
python scripts/run_skill_evals.py --no-write       # TQ-7: 18/18
python skills/brain-query/scripts/brain_query.py "why youtube scope instead of force-ssl" --no-log   # SK-5
```

Then on GitHub: the **Actions** tab (CI with lint, 3-OS tests, build, secrets, skills, brain
validation), `docs/testing/defect-log.md` (DEF-001..005; DEF-005 was found in the first live
run), and the `brain/` folder in Obsidian (graph view).

## 4. Traceability walkthrough (2 min)

[[prompt-injection-untrusted-metadata]] (`brain/resources/`) -> **ADR-0005** (confirmation gate)
-> `src/yt_mcp/services/playlist.py::create_playlist` (`confirmed is not True`, hash, expiry)
and `server.py` (`StrictBool`) -> `tests/security/test_security.py::test_hostile_titles_cannot_bypass_confirmation`
-> skill video-to-playlist step 5 -> eval V2P-3. Matrix: `docs/traceability.md`.

## Likely TA questions (have an answer ready)

| Question | Short answer | Where |
|---|---|---|
| Why not use YouTube's related videos? | Deprecated in 2023; we rank locally with TF-IDF + cosine + weighted features | ADR-0004, `services/similarity.py` |
| How do you stop the AI creating playlists on its own? | Server gate: strict boolean, stored proposal + SHA-256 hash, expiry; titles are untrusted data | ADR-0005 |
| What if quota runs out mid-way? | Pre-flight rejection before any call; partial creation is reported and resumes in the same playlist | ADR-0007, `quota.py` |
| Is this watch history? | No - the API doesn't expose it; we use likes, subscriptions, playlists and say so | FR-4 output `notice` |
| How are secrets protected? | `~/.yt-mcp` (outside repo, 0600), log redaction, secret scanning in CI | `logging_setup.py`, NFR-5 |
| How did you use AI? | AI-assisted, human-reviewed, recorded in the brain | `brain/projects/yt-mcp/sessions/` |

## If something breaks during the demo

| Symptom | Fix |
|---|---|
| yt-mcp missing in Claude Desktop | quit (Cmd+Q) and reopen; Settings -> Developer shows logs |
| `AUTH_EXPIRED` / `AUTH_REQUIRED` | `scripts/oauth_login.py`, pick the same account/channel |
| Playlist "does not exist" on YouTube | browser is on another channel - avatar -> Switch account |
| Network/API down | `scripts/run_full_demo.sh` or set `YT_MCP_MODE=replay` and restart Claude Desktop |
