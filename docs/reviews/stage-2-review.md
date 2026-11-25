# Stage 2 review: Design

**Deliverables:** `docs/design/architecture.md` (layered/component, UML class, sequence,
state, ER, domain and deployment diagrams), ADR-0001 ... ADR-0007, brain-refine and brain-query
skills, first local-check.

## What worked
- The provider interface plus replay fixtures let the whole system be built and tested offline.
- Writing ADRs that cite vault notes made the "why" traceable (validated in CI).
- Putting the confirmation gate in the server, not the AI client, simplified the security
  argument (ADR-0005).

## What failed / was hard
- ADRs were drafted with AI help after the code existed. They still need a real team
  discussion before switching from *Proposed* to *Accepted*.
- MCP Python SDK 2.x renamed APIs (`FastMCP` -> `MCPServer`); 1.x examples were misleading.

## What to improve
- Hold a 30-minute design review per ADR; record the decision and dissent in the ADR.
- Keep diagrams in Mermaid next to the code so they are updated in the same PR.

_Review owners: all three members._
