---
name: local-check
description: Verify a local YT-MCP checkout end to end. Builds the project, runs the automated tests, starts the MCP server over stdio and calls one read-only tool (get_video_details), then reports pass or fail for each step. Use before opening a PR, before a stage submission, or when the server misbehaves.
license: MIT
metadata:
  requirements: "SK-2, TQ-1, TQ-3, NFR-1"
  version: "1.0"
---

# local-check (SK-2)

Run the four checks and report PASS/FAIL per step. No YouTube quota is used by default
(replay mode with fixtures).

## Command

From the repository root, with the development dependencies installed (`python -m pip install -e ".[dev]"`):

```bash
python skills/local-check/scripts/local_check.py
```

Options:

- `--skip-tests` - skip step 2 (useful when you only changed docs).
- `--live` - call the read-only tool against the real API in step 4 (needs `YT_MCP_API_KEY`;
  costs 1 quota unit). Never use in CI.
- `--video <id>` - video to fetch in step 4 (default: fixture `pyBasics001`).
- `--json` - print machine-readable results.

## Steps performed

1. **Build** - builds a source distribution and wheel into a disposable directory using the installed build backend.
2. **Tests** - `pytest -q` (unit, integration, end-to-end, negative, security; live tests excluded).
3. **Start server** - launches `python -m yt_mcp` over stdio and completes the MCP handshake;
   verifies all 9 tools and both skill resources are listed.
4. **Read-only call** - `get_video_details` returns `ok: true` with a title and duration.

## Reporting

Print the table produced by the script, for example:

```
STEP              RESULT  DETAIL
build             PASS    source distribution and wheel built
tests             PASS    92 passed
start_server      PASS    9 tools, 2 resources
read_only_call    PASS    pyBasics001: "Python for Beginners..." (18.33 min)
OVERALL           PASS
```

If any step fails, show its detail line, stop guessing, and point to the failing command so a
human can reproduce it. Exit code is non-zero on failure.

## References (second brain)

- [MCP stdio, tools and resources](../../brain/resources/mcp-stdio-tools-resources.md)
- [Python MCP SDK v2](../../brain/resources/python-mcp-sdk-v2.md)
