---
title: MCP stdio, tools and resources
type: research
status: distilled
created: 2026-11-25
updated: 2026-11-25
authors: [Naman Jindal]
tags: [mcp, protocol]
requirements: [TQ-3, SK-2, FR-8]
sources: [https://modelcontextprotocol.io/specification, https://modelcontextprotocol.io/specification/2025-06-18/basic/transports#stdio]
ai_assisted: true
---
# MCP stdio, tools and resources

## Key points

- MCP messages are **JSON-RPC 2.0**. With the **stdio** transport the client launches the server as a subprocess and exchanges newline-delimited messages over stdin/stdout.
- The server **must not write anything to stdout that is not a valid MCP message**; logs go to stderr.
- **Tools** are model-invoked functions with a JSON Schema for inputs. A tool result can set `isError: true` so the model knows the call failed and can recover.
- **Resources** are read-only content addressed by URI (e.g. `skill://video-to-playlist`), chosen by the application or user.
- Tool annotations (`readOnlyHint`, `destructiveHint`, `idempotentHint`) are hints only; they are not security controls.

## Implications for YT-MCP

- `logging_setup.py` sends all logs to stderr and redacts secrets ([[NFR-5]], SRS 3.4).
- Every tool returns `{ok, ...}` or `{ok: false, error: {code, message, next_action}}` with `isError` set ([[FR-8]]).
- The two skill instructions are served as MCP resources (SRS 3.3).
- E2E tests drive the real protocol through the SDK client ([[TQ-3]]). **local-check** launches the stdio server as a subprocess ([[SK-2]]).

## Related requirements

[[TQ-3]] [[SK-2]] [[FR-8]]

## Sources

- https://modelcontextprotocol.io/specification
- https://modelcontextprotocol.io/specification/2025-06-18/basic/transports#stdio
