# ADR-0001: Runtime and language - Python 3.11+ with the official MCP Python SDK v2

- **Status:** Proposed (implemented in v0.4.0; team to confirm in Stage 2 review)
- **Date:** 2026-11-25
- **Deciders:** Kabir Ahuja, Aryan Malik, Naman Jindal
- **Requirements:** SRS 2.4, Appendix C (language/runtime), FR-7.1, TQ-1..TQ-3, SK-2

## Context

SRS 2.4 leaves the language, runtime and persistence to design. The server must speak MCP
over stdio ([[mcp-stdio-tools-resources]]), run on Windows/macOS/Linux, be testable offline
with fixtures, and every member must be able to explain every merged line.

## Options considered

1. **TypeScript + `@modelcontextprotocol/sdk`** - first-class SDK, strong typing; needs a
   build step, a separate SQLite package and a JS test stack.
2. **Python 3.11+ + official `mcp` SDK v2** - concise decorators that generate JSON Schemas
   from type hints, in-process client for end-to-end tests, `sqlite3` and `zoneinfo` in the
   standard library, `pytest` for all test levels ([[python-mcp-sdk-v2]]).
3. **Go / Rust** - fast single binaries, but unofficial or younger SDKs and less team experience.

## Decision

Option 2: Python >= 3.11 with `mcp>=2.3,<3` (`MCPServer`), `httpx` for HTTPS with explicit
timeouts, standard-library `sqlite3` for persistence, `pytest` + `ruff` for quality.
TF-IDF and cosine similarity are implemented by hand (no scikit-learn) to keep them explainable
([[tfidf-cosine-similarity]]).

## Consequences

- Two runtime dependencies (`mcp`, `httpx`) keep installation simple for the demo machine.
- `mcp` 2.x renamed `FastMCP` to `MCPServer`; tutorials for 1.x do not apply verbatim.
- `StrictBool` from pydantic is available for the confirmation flag.
- Python startup is slower than a compiled binary (irrelevant for a local stdio server).

## Evidence

- [[python-mcp-sdk-v2]] - API used (`MCPServer`, in-process `Client`, `CallToolResult`)
- [[mcp-stdio-tools-resources]] - stdio rules (stdout reserved for protocol)
- [[tfidf-cosine-similarity]] - algorithm small enough to implement directly
