# MMA-001 — Mission Architecture Principles and Mandatory Implementation Rules

**Status**: Normative  
**Version**: 0.1  
**Keywords**: MUST, MUST NOT, SHOULD, MAY (RFC 2119)

## 1. Purpose

This document establishes the mandatory architectural rules for systems that implement the Mission Architecture Profile (MAP). These rules exist so that an engineering team—or an AI coding agent—can build mission management capabilities without inventing the architecture each time.

## 2. Foundational Concepts

- **Services define responsibility.**
- **State defines operational truth.**
- **Events and logs define history.**

## 3. Mandatory Rules

### Rule 1 — Every operational capability has a defined architectural owner

Every operational capability MUST have a clearly defined architectural owner and implementation boundary. The implementation MUST use the appropriate OMS or MAP component type (see `docs/component-taxonomy.md`). A capability MAY be realized as an OMS Service, Subsystem, Adapter, Isolator, or a MAP domain service, depending on its responsibility — not every capability MUST become a new microservice.

Whatever the component kind, the implementation MUST provide:

- A defined responsibility.
- A clearly identified authoritative data owner.
- Explicit input and output contracts.
- A documented state model (where stateful).
- A lifecycle and health model.
- A structured logging and event interface.
- A versioned API (or Service Contract for OMS-facing UoRs).

A component MUST NOT directly modify another component’s authoritative data. It MAY request a transition via a command; the owning component decides validity.

**Example service responsibilities** (illustrative):

| Service | Responsibility |
|---------|----------------|
| Mission Service | Mission lifecycle and overall progress |
| Platform Service | Aircraft/platform availability and status |
| Assignment Service | Primary ownership and supporting assignments |
| Task Service | Task lifecycle and completion |
| Operator Service | Operator availability and workload |
| Sensor Service | Sensor configuration and status |
| Track Service | Track information and provenance |
| Event Service | Mission event history |
| Debrief Service | Mission reconstruction and analysis |

Not every named capability is the same *kind* of component. Sensor/device interfaces (OMS Subsystem/Adapter), platform domain services (≠ OMS Platform), and **Isolators** (OMS boundary to external elements — not “gateway”, and not UCI Gateway Capability) MUST be classified before implementation — see `docs/component-taxonomy.md`. AMS GRA is an **onboard** mission-system GRA. Cross-service mission behavior is defined in `docs/MMA-002-mission-thread-architecture.md`.

### Rule 2 — Separate commands, queries, events, and state

| Concept | Purpose | Example |
|---------|---------|---------|
| Command | Request an action | Assign aircraft |
| Query | Ask for information | Get aircraft status |
| Event | Report something that happened | Aircraft assigned |
| State | Current authoritative condition | Aircraft assigned to Team A |

A published message MUST NOT be treated as proof that a command succeeded. Commands can fail; events record actual occurrences.

### Rule 3 — Every operational entity has an explicit state machine

No implicit state hidden in frontend logic, database flags, or message-processing code.

Every stateful entity MUST define:

- Allowed states.
- Valid transitions.
- Transition authority.
- Preconditions.
- Resulting events.
- Failure reasons.
- Timeout behavior.
- Recovery behavior.

Business state, execution state, and data freshness state MUST be distinct.

### Rule 4 — State changes must be auditable

Every state transition MUST create an immutable record conforming to `schemas/events/state-transition-event.schema.json`, which extends the canonical envelope in `schemas/common/event-envelope.schema.json`. At minimum:

- Envelope: `event_id`, `event_type`, `schema_version`, `occurred_at`, `producer`, `correlation_id`, `actor` (`id` / `kind` / `auth_method`)
- `entity.type`, `entity.id`
- `transition.from`, `transition.to` (plus `reason_code` / `reason` when applicable)
- `causation_id` and `version` when applicable
- `mission_id` when mission-scoped

Actor shape MUST match `schemas/common/actor-context.schema.json` (aligned with `VerifiedActorContext.to_event_actor()`). Do not invent parallel `actor.type` fields.

State-changing operations MUST persist the state change and corresponding event atomically (transactional outbox or equivalent). A successful state update with a missing history record is a conformance failure.

### Rule 5 — Distinguish operational events from technical logs

Three correlated streams MUST be maintained:

1. **Operational event stream** — What happened in the mission?
2. **Application log stream** — What was the software doing?
3. **Telemetry stream** — How well was the system performing?

All three MUST share common identifiers (`mission_id`, `service_id`, `correlation_id`, `causation_id`, `entity_id` where applicable, `timestamp`).

Mission history MUST NOT be reconstructed from application logs alone.

### Rule 6 — Every service must expose health and lifecycle

Every service MUST expose:

| Interface | Purpose |
|-----------|---------|
| health | Is the service alive? |
| readiness | Can it perform its responsibility? |
| status | What is its current operational condition? |
| capabilities | What functions does it support? |
| dependencies | Which dependencies are available? |
| metrics | How is it performing? |
| version | What implementation and contract versions are running? |

Health and readiness are distinct. Services MUST report degraded conditions rather than simply disappearing.

### Rule 7 — Design for replay and reconstruction

The system MUST support:

- Reconstructing mission state at a specified time.
- Reconstructing the sequence of state transitions for an entity.
- Identifying which operator or service initiated a change.
- Finding rejected commands and their reasons.
- Identifying missing, delayed, or out-of-order information.
- Comparing planned activity against actual activity.

Each service owns its **authoritative current state**. The immutable operational event journal is the authoritative record of **recorded historical changes and decisions**. Historical state is reconstructed from validated events and applicable snapshots. Periodic snapshots and correlated technical logs/telemetry are permitted and expected. Full event sourcing is not required for every service; it is required where historical reconstruction is a core capability.

Reconstruction MUST meet the guarantees in `docs/MMA-002-mission-thread-architecture.md` §10 (deterministic order, dedupe, gap detection, as-of queries, explicit incompleteness).

## 4. Standard Service Anatomy

Every service SHOULD follow this structure:

```
services/<service-name>/
  contracts/          # commands, queries, events, schemas
  domain/             # entities, state machines, policies
  application/        # use cases, handlers
  infrastructure/     # persistence, messaging, outbox
  observability/      # logging, metrics, tracing
  api/
  tests/              # unit, integration, contract, state_transitions
  SERVICE.md
```

Business rules MUST NOT reside exclusively in frontend components, message handlers, database triggers, or shared utility libraries with hidden side effects. A service MUST be testable independently of its UI and message transport.

## 5. AI Skill and MCP

The AI Skill MUST be usable independently of the MCP server. An AI coding agent MUST be able to implement a conformant service from the specification alone. The MCP adds interactive discovery, validation, and diagnostic capabilities.

## 6. Conformance

An implementation is MAP-conformant if and only if it satisfies the rules in this document, the OpenSpec scenarios, the published JSON Schemas, and the automated conformance test suite.
