# Normative Architecture Specification — Mission Architecture Profile (MAP)

> **Superseded for normative rules.**  
> This document is retained for historical context only.  
> Authoritative guidance is:
>
> - `docs/MMA-001-principles.md` — mandatory rules (including Rule 7: authoritative current state **plus** immutable event journal)
> - `docs/MMA-002-mission-thread-architecture.md` — cross-service mission-thread behavior
> - `docs/component-taxonomy.md` / `docs/standards-routing.md` — component classification and standards routing
> - `services/` — canonical reference implementations
>
> Do **not** treat the older “events are the single source of truth / state only by replay” wording below as current MAP policy. MMA-001 explicitly permits authoritative current-state storage alongside the journal.

## 1. Scope and Goals
MAP specifies the observable behavior, contracts, and data shapes for mission management systems that must support:
- Mission lifecycle management (planning → execution → closeout)
- Real-time observability of state changes
- Full historical reconstruction and debrief
- Independent auditability without relying solely on opaque application internals

## 2. Core Concepts (historical summary)

### 2.1 Mission Aggregate
A Mission is a primary aggregate. **Current MAP posture:** the owning service keeps authoritative current state; the event journal is the authoritative record of recorded historical changes (see MMA-001 Rule 7). Full event-sourcing everywhere is not mandatory.

### 2.2 Event Journal
- Append-only operational history with a common envelope.
- Used for audit, debrief, and reconstruction — not as a second owner of live domain state.

### 2.3 Service Contracts
Services expose:
- Commands (intent to change state)
- Queries (current authoritative state)
- Events (what actually happened)

Prefer MMA-001 / MMA-002 / OpenSpec over this file when they disagree.
