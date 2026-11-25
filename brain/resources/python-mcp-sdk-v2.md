---
title: Python MCP SDK v2
type: research
status: distilled
created: 2026-11-25
updated: 2026-11-25
authors: [Kabir Ahuja]
tags: [mcp, python, tooling]
requirements: [SK-2, TQ-3]
sources: [https://github.com/modelcontextprotocol/python-sdk, https://py.sdk.modelcontextprotocol.io/v2/migration/]
ai_assisted: true
---
# Python MCP SDK v2

## Key points

- In `mcp` 2.x the high-level server class `FastMCP` was renamed **`MCPServer`**: `from mcp.server.mcpserver import MCPServer`.
- Tools are registered with the `@server.tool()` decorator. Type hints (including `Annotated[..., Field(description=...)]`) become the JSON Schema.
- A tool may return a `CallToolResult` directly to control `is_error` and `structured_content`.
- pydantic `StrictBool` makes the schema reject `"true"`/`"yes"` strings instead of coercing them.
- `mcp.Client(server)` connects to an `MCPServer` **in-process**, which is ideal for end-to-end tests. `Client(StdioServerParameters(...))` launches a real stdio subprocess.
- `server.run("stdio")` starts the stdio transport.

## Implications for YT-MCP

- Pinned `mcp>=2.3,<3` in `pyproject.toml` (ADR-001).
- E2E tests use the in-process client ([[TQ-3]]). **local-check** uses the stdio subprocess ([[SK-2]]).
- `create_playlist.confirmed` uses `StrictBool` (see [[prompt-injection-untrusted-metadata]]).

## Related requirements

[[SK-2]] [[TQ-3]]

## Sources

- https://github.com/modelcontextprotocol/python-sdk
- https://py.sdk.modelcontextprotocol.io/v2/migration/
