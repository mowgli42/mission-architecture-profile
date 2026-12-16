# MMA-002 — Mission Thread Architecture

**Status**: Normative (prototype / graham-bell)  
**Depends on**: MMA-001, `docs/component-taxonomy.md`, `docs/standards-routing.md`, `docs/uci-message-map.md`  
**Keywords**: MUST, MUST NOT, SHOULD, MAY (RFC 2119)

## 1. Purpose

MAP already explains how to build well-behaved services. This document explains how those services **collectively** create a coherent, observable, time-sensitive mission-management capability.

MAP MUST define cross-service behavior for mission threads — not only per-service ownership.

## 2. Non-goals

- Not a requirement that every box below is a separate deployable microservice.
- Not an operational employment / ROE manual.
- Not a claim that F2T2EA is the only mission process MAP may support.
- Not a replacement for OMS/UCI/AMS GRA/A-GRA contracts (`docs/standards-routing.md`).

## 3. Mission-management outcomes

A MAP-conformant mission-management system MUST be able to:

1. Represent mission objectives and priorities.
2. Maintain awareness of platforms, operators, sensors/capabilities, and other resources.
3. Represent tasks and their dependencies.
4. Maintain awareness of changing conditions (availability, overload, incorrect assignment).
5. Preserve an auditable history of what happened.
6. Support human supervision and after-action reconstruction with explicit evidence gaps.

## 4. Conceptual architecture (concerns)

| Concern | Responsibility | Typical owner |
|---------|----------------|---------------|
| Mission management / supervision | Objectives, priorities, progress view, human oversight | Mission application + Mission Service |
| Mission context | Mission lifecycle state | Mission Service |
| Task lifecycle | Activity state machine | Task Service |
| Assignment relationships | Resource ↔ activity links | Assignment Service |
| Operator availability / workload | Human resource truth | Operator Service |
| Platform entity status | Managed platform availability | Platform domain service |
| Track / observation products | World-state continuity & provenance | Track Service (+ sensor interfaces) |
| Operational event journal | Durable correlated history | Event journal / owning services' outboxes |
| Reconstruction / assessment | Planned vs actual; evidence coverage | Debrief Service (read-only over journal) |

Ownership of information does **not** imply exclusive responsibility for *using* that information. Consumers MUST NOT become second owners.

## 5. F2T2EA as an architectural concern (not six services)

F2T2EA (Find, Fix, Track, Target, Engage, Assess) is an **iterative, often parallel** information lifecycle. Stages MUST NOT be implemented as six mandatory peer microservices. Stages MAY run concurrently (e.g. track updates while engage tasks execute).

| Stage | Architectural concern | Information MAP MUST preserve |
|-------|----------------------|-------------------------------|
| Find | Observation ingestion | Source, timestamp, provenance, quality |
| Fix | Information refinement | Identity confidence, location quality, uncertainty |
| Track | Continuity | Track history, updates, lineage, freshness |
| Target | Decision-support workflow | Decision provenance, constraints, authorization status |
| Engage | Authorized activity management | Approved activity, execution status, recorded outcomes |
| Assess | Outcome reconstruction | Evidence, observed results, assessment provenance |

As information moves between stages, consumers MUST be able to distinguish at least:

- original observation  
- derived interpretation  
- updated assessment  
- stale record  
- human-approved determination  
- AI-generated recommendation  
- system-executed action  
- verified outcome  

Use envelope `provenance.fact_kind` (`schemas/common/event-envelope.schema.json`) when recording these distinctions.

Other mission-thread definitions MAY be configured; F2T2EA is the default reference model, not the exclusive one.

## 6. Cross-service behavioral contracts (normative examples)

MAP MUST document expected propagation for resource and mission changes. Minimum scenarios:

### 6.1 Platform becomes unavailable

1. **Platform domain service** accepts the transition; persists state + outbox event atomically.
2. Dependent **Assignment** consumers evaluate PRIMARY/SUPPORTING links that reference the platform.
3. Affected **Task** entities are evaluated (e.g. enter BLOCKED or remain IN_PROGRESS with degraded freshness — per task rules).
4. **Mission Service** receives resulting changes as events/claims; updates mission-level status/progress **without** inventing platform/task authoritative state.
5. Operators are informed via queries/subscriptions over correlated events.
6. The journal retains the full causation chain (`correlation_id` / `causation_id`).

### 6.2 Assignment vs execution

- **Assigned** ≠ **actively executing**.
- **Accepted** ≠ **execution started**.
These distinctions MUST appear in entity/workflow state machines (MMA-001 Rule 3: entity state vs workflow state vs operational assessment).

### 6.3 AI recommendation vs authorized decision

An AI recommendation (`provenance.fact_kind = ai_recommendation`) MUST NOT become an authorized decision solely because a downstream service accepted a message. Authorization / consent remains an explicit step (see UCI Consent* patterns in `docs/uci-message-map.md` and MAP policies).

## 7. Resource management concepts

Services SHOULD model (even if initially as fields on existing aggregates):

| Concept | Purpose |
|---------|---------|
| Resource capability | What the resource can provide |
| Resource availability | Whether it can be assigned |
| Resource commitment | Work it is already committed to |
| Assignment relationship | Which resource supports which activity |
| Task dependency | What must complete/unblock another activity |
| Operator workload | Current operator responsibility load |
| Team responsibility | Team ownership/support of an activity |
| Resource constraint | What prevents assignment |

Hybrid supervision models (central supervisor + multiple operating teams; one operator supporting multiple platforms) MUST be representable without assuming exclusive 1:1 operator↔platform ownership.

## 8. Mission progress (derived assessment)

Mission progress MUST NOT be defined solely as “percent of tasks completed.”

Progress is a **derived assessment** owned at mission level, based on:

- Objective status  
- Task completion and blocking conditions  
- Dependency status  
- Resource availability  
- Freshness of relevant operational information  
- Outstanding decisions  
- Assessment completeness  

The Mission Service owns mission-level status and priorities. It MUST NOT silently overwrite authoritative task/platform/assignment state owned elsewhere.

## 9. Event language

All cross-service operational facts MUST use the canonical envelope in `schemas/common/event-envelope.schema.json` (snake_case) and actor shape in `schemas/common/actor-context.schema.json`.

State transitions use `schemas/events/state-transition-event.schema.json`. Mission-scoped domain events use `schemas/events/mission-event.schema.json`.

## 10. Reconstruction requirements (debrief)

Reconstruction MUST:

1. Be deterministic given the same validated event set (ordering independent of input shuffle).  
2. Deduplicate by `event_id`.  
3. Detect sequence/version gaps when versions/sequences are present.  
4. Support as-of historical queries.  
5. Report evidence coverage / incompleteness rather than silently presenting a complete-looking history.  
6. Keep analytical commentary separate from recorded facts (MMA-001 Principle 5 / Rule 5–7).

## 11. Conformance levels (preview)

| Level | Question |
|-------|----------|
| 1 — Service | Does the component follow MAP ownership, state, events, identity? |
| 2 — Integration | Do contracts, correlation, duplicates, and dependency failures behave correctly? |
| 3 — Mission thread | Do independently implemented services collectively support a mission workflow with reconstructable history? |

Level 3 scenarios live under `openspec/specs/mission-thread/`. A service is not complete solely because unit tests and HTTP 200s pass — it MUST demonstrate contribution to a mission thread when claiming mission-management conformance.

## 12. Related documents

- MMA-001 principles  
- Component taxonomy / standards routing / UCI message map  
- SPIFFE identity (`docs/spiffe-identity.md`) — production MUST strip client-supplied identity headers at trusted ingress  
