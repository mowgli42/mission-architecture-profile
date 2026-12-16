# Mission Architecture Profile (MAP)

An opinionated implementation architecture for observable, stateful, auditable mission management systems.

MAP is a complementary **implementation profile** to standards such as Open Mission Systems (OMS). OMS standardizes *how* components communicate. MAP standardizes *how to build* components that can be operated, understood, diagnosed, and reconstructed after a mission.

## Core Foundation

Three concepts are foundational:

1. **Services define responsibility** — Every operational capability has a clearly defined service boundary, API, ownership, and lifecycle.
2. **State defines operational truth** — Every important mission object has an explicit state model, valid transitions, and a record of why its state changed.
3. **Events and logs define history** — Every significant action, decision, state transition, and failure is recorded in a common, correlated event model.

The objective is not merely interoperability. It is to make the system understandable, observable, diagnosable, and reconstructable.

## Positioning

| Layer | Role |
|-------|------|
| OMS / UCI / AMS GRA | Interoperability contracts (OMS Mission Package UoRs; UCI messages; AMS GRA = **onboard** mission-system GRA) |
| **MAP (this repo)** | Implementation rules, service patterns, state models, event contracts, operational observability |
| Mission applications | Ground control, fleet management, sensor management, task management, operator workflows, debriefing |
| Runtime infrastructure | Message bus, persistent state, event journal, telemetry, identity, audit, service lifecycle |

## Five Non-Negotiable Principles

1. **No ownerless state** — Every authoritative data element belongs to exactly one service.
2. **No invisible transitions** — Every operational state change has an auditable event.
3. **No untraceable operations** — Every command and resulting operation has a correlation and causation chain.
4. **No ambiguous health** — Operational condition, service health, and data freshness are distinct.
5. **No unprovable debrief conclusions** — Historical facts must be distinguishable from AI-generated analysis.

## Deliverables

| Deliverable | Location | Status |
|-------------|----------|--------|
| Normative architecture specification (MMA-001+) | `docs/MMA-001-principles.md` | In progress |
| Mission thread architecture (MMA-002) | `docs/MMA-002-mission-thread-architecture.md` | Draft |
| Canonical event envelope + actor context | `schemas/common/` | Draft |
| Component taxonomy (sensor / platform / Isolator; OMS-aligned) + AI templates | `docs/component-taxonomy.md` | Draft |
| Standards routing (classify → OMS / UCI / AMS GRA / A-GRA / product stds) | `docs/standards-routing.md` | Draft |
| UCI message map (own-platform vs Entity/Product; Opaque escape; tasking) | `docs/uci-message-map.md` | Draft |
| OpenSpec requirements using Gherkin scenarios | `openspec/` | Initial |
| JSON Schema definitions for service contracts and events | `schemas/` | Initial |
| Reference service implementation | `reference-service/` | Stub |
| AI coding Skill | `skills/` | Updated |
| MCP server | `mcp/` | Stub |
| Automated conformance test suite | `tests/conformance/` | Stub |
| Reference mission reconstruction and debriefing | `debrief/` | Stub |

## Quick Start

1. Read `docs/MMA-001-principles.md` (mandatory rules).
2. Read `docs/MMA-002-mission-thread-architecture.md` for cross-service mission-thread / F2T2EA behavior.
3. Read `docs/component-taxonomy.md` if the capability touches sensors, platforms, or Mission Package boundaries — classify kind before scaffolding.
4. Read `docs/standards-routing.md` and `docs/uci-message-map.md` after classification.
5. Emit events using `schemas/common/event-envelope.schema.json` (snake_case) + actor-context.
6. Use the AI Skill in `skills/` (10-step workflow) when generating new services.

## License
MIT
