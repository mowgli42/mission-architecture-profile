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

### Rule 1 — Every capability is a service

Every operational capability MUST be realized as a service with:

- A defined responsibility.
- A clearly identified authoritative data owner.
- Explicit input and output contracts.
- A documented state model (where stateful).
- A lifecycle and health model.
- A structured logging and event interface.
- A versioned API.

A service MUST NOT directly modify another service’s authoritative data. It MAY request a transition via a command; the owning service decides validity.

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

Not every named capability is the same *kind* of component. Sensor/device interfaces (OMS Subsystem/Adapter), platform domain services (≠ OMS Platform), and **Isolators** (OMS boundary to external elements — not “gateway”, and not UCI Gateway Capability) MUST be classified before implementation — see `docs/component-taxonomy.md`. AMS GRA is an **onboard** mission-system GRA.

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

Every state transition MUST create an immutable record containing at minimum:

- `event_id`, `entity_id`, `entity_type`
- `previous_state`, `new_state`
- `timestamp`, `actor_id`, `source_service`
- `reason_code`, `reason_text`
- `correlation_id`, `causation_id`
- `version`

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

Authoritative current-state storage, an immutable operational event journal, periodic snapshots, and correlated technical logs/telemetry are all permitted and expected. Full event sourcing is not required for every service; it is required where historical reconstruction is a core capability.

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
