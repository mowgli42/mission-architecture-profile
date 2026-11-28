# Normative Architecture Specification — Mission Architecture Profile (MAP)

## 1. Scope and Goals
MAP specifies the observable behavior, contracts, and data shapes for mission management systems that must support:
- Mission lifecycle management (planning → execution → closeout)
- Real-time observability of state changes
- Full historical reconstruction and debrief
- Independent auditability without relying on application state

## 2. Core Concepts

### 2.1 Mission Aggregate
A Mission is the primary aggregate. Its current state is derived solely by replaying its event stream.

Key identity: `missionId` (UUID).

### 2.2 Event Log
- Append-only, ordered by sequence number per aggregate.
- Every event has a stable envelope (see JSON Schema).
- Events are the single source of truth.

### 2.3 Projections
- Read models are projections of the event log.
- Projections may be rebuilt at any time from the log.

### 2.4 Service Contracts
Services expose:
- Commands (intent to change state)
- Queries (current projected state)
- Events (what actually happened)

## 3. Mission Lifecycle (Normative)
The following states and transitions are normative:

```
Draft → Planned → Approved → Executing → Completed
                ↓
             Cancelled
                ↓
             Aborted (from Executing)
```

State transitions MUST be driven by accepted commands that produce corresponding events.

## 4. Observability Requirements
- Every accepted command that mutates state MUST produce at least one domain event.
- Events MUST be published to an observable channel (topic, log, or equivalent).
- Correlation and causation identifiers MUST be present for distributed tracing.

## 5. Auditability and Reconstruction
- The complete ordered event stream for a mission MUST be sufficient to reconstruct:
  - Final state
  - Any intermediate state
  - The exact sequence of decisions and actions
- Reconstruction implementations MUST be deterministic given the same event stream.

## 6. Versioning
- Event schemas follow additive-only evolution for a given event type.
- Breaking changes require a new event type (e.g., `MissionStarted_v2`).
- Upcasters MAY be used to normalize older events for new projections.

## 7. Conformance
An implementation is MAP-conformant if and only if it:
1. Emits events matching the published JSON Schemas.
2. Satisfies the OpenSpec scenarios.
3. Passes the automated conformance test suite.
4. Can reconstruct mission state solely from its event log.

## 8. Non-Goals
- Specific technology choices (language, database, message bus) beyond the contracts.
- UI or operator interface design.
- Authorization/authentication mechanisms (must be layered on top).
