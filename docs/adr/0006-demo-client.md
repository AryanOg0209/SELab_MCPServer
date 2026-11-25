# ADR-0006: MCP client for the Stage 4 demonstration

- **Status:** Proposed (team to confirm before Stage 4)
- **Date:** 2026-11-25
- **Deciders:** Kabir Ahuja, Aryan Malik, Naman Jindal
- **Requirements:** Stage 4 (demonstrate FR-1..FR-5 in an MCP client), Appendix C

## Context

Any MCP client with stdio support can drive the server ([[mcp-stdio-tools-resources]]).
The demo must show tool calls, the proposal preview, the explicit confirmation step and the
skills.

## Options considered

1. **Claude Desktop** - stdio servers via `claude_desktop_config.json`, shows tool calls and
   asks the user before running tools; reads MCP resources.
2. **Claude Code (CLI/VS Code)** - `claude mcp add`; also runs the repository's skills
   (`local-check`, `brain-query`) directly from the repo.
3. **MCP Inspector** (`npx @modelcontextprotocol/inspector`) - raw tool calls; no LLM, good
   as a fallback to prove the server works.

## Decision

Primary: **Claude Desktop** for FR-1..FR-5 and video-to-playlist; **Claude Code** for
local-check and brain-query from the repository; **MCP Inspector** as fallback if network or
model access fails. Configuration snippets are in `README.md`.

## Consequences

- Rehearse once in replay mode (no quota) and once live (requires API key + OAuth client,
  re-authorised within 7 days - [[oauth-testing-mode-7-day-expiry]]).

## Evidence

- [[mcp-stdio-tools-resources]] - stdio transport and resources
- [[agent-skills-format]] - skills runnable by the client
