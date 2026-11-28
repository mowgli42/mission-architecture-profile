# Mission Architecture Profile (MAP)

An opinionated implementation architecture for observable, stateful, auditable mission management systems.

## Purpose
MAP defines a normative, implementation-oriented architecture for systems that manage missions (e.g., flight test, operational, training, or contingency missions) with the following non-negotiable properties:

- **Observable**: Every meaningful state change is emitted as a typed, versioned event.
- **Stateful**: Current mission state is a pure projection of the ordered event log.
- **Auditable**: The event log is immutable, append-only, and sufficient for full reconstruction and forensic debrief.

The architecture is deliberately opinionated so that teams building mission-planning, mission-execution, or post-mission analysis systems can share contracts, tooling, and conformance tests.

## Deliverables

| Deliverable | Location | Status |
|-------------|----------|--------|
| Normative architecture specification | `docs/architecture.md` | Initial |
| OpenSpec requirements (Gherkin scenarios) | `openspec/` | Initial |
| JSON Schema definitions for service contracts and events | `schemas/` | Initial |
| Reference service implementation | `reference-service/` | Stub |
| AI coding Skill | `skills/` | Stub |
| MCP server | `mcp/` | Stub |
| Automated conformance test suite | `tests/conformance/` | Stub |
| Reference mission reconstruction and debriefing implementation | `debrief/` | Stub |

## Quick Start
1. Read `docs/architecture.md`.
2. Review the OpenSpec in `openspec/specs/`.
3. Validate events against `schemas/events/`.
4. Run the reference service and conformance tests (once implemented).

## Design Principles
- Event-sourced aggregates for missions and related entities.
- Explicit service contracts (commands, queries, events).
- Reconstruction-first: debrief and audit must be possible from the event log alone.
- Minimal external dependencies in the normative core.
- AI-assisted implementation via the provided Skill and MCP server.

## License
MIT (or as specified in LICENSE).
