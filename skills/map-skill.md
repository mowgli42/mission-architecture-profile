# Mission Architecture Engineering Skill

## Mandatory Rules

1. Every operational capability MUST have a defined architectural owner and the correct component kind (taxonomy) — not every capability is a new microservice.
2. Every mutable entity MUST have an authoritative data owner.
3. Every stateful entity MUST have an explicit state machine (entity vs workflow vs operational assessment remain distinct).
4. All state transitions MUST be validated by the owning service.
5. All state transitions MUST generate auditable operational events matching `schemas/events/state-transition-event.schema.json` (canonical envelope + actor-context).
6. All commands MUST have unique identifiers.
7. All related operations MUST propagate correlation IDs and causation IDs.
8. Services MUST emit structured logs.
9. Services MUST expose health and readiness (distinct from data freshness).
10. Service contracts MUST be versioned.
11. Business logic MUST NOT reside exclusively in the UI.
12. Services MUST NOT directly modify another service's authoritative data.
13. Event publication MUST be reliable and recoverable (transactional outbox or equivalent).
14. Historical mission reconstruction MUST be supported with explicit incompleteness reporting.
15. Actor identity MUST come from a verified context (`VerifiedActorContext` / SPIFFE), never from an untrusted request body. Production ingress MUST strip client-supplied identity headers.

## Before Implementing a Service (mandatory workflow)

The AI MUST follow these steps in order:

1. **Understand the mission capability** — Which mission-thread activities does this support (see `docs/MMA-002-mission-thread-architecture.md`)? What operational problem does it solve?
2. **Classify the component** — `docs/component-taxonomy.md` §6.1 checklist (sensor_interface / platform_domain_service / isolator / domain_service). Do not confuse Isolator, UCI Gateway Capability, and operator-gateway.
3. **Identify ownership** — Authoritative data, consumers, and explicit non-goals / never-own list.
4. **Identify external contracts** — `docs/standards-routing.md` and `docs/uci-message-map.md`; list OMS/UCI/AMS GRA/A-GRA/product standards and revisions.
5. **Define domain contracts** — Entities, commands, queries, events (update `schemas/` / OpenSpec first), states and transitions.
6. **Define cross-service behavior** — Propagation on dependency failure; how this service reacts to platform/task/assignment events (MMA-002 §6).
7. **Define security and authority** — Verified actor, policy allow-lists, recommend vs request vs authorize; AI recommendations must not silently become authorizations.
8. **Implement** — Follow MMA-001 anatomy and reference conventions; emit `schema_version` and actor `{id,kind,auth_method}`.
9. **Validate** — Schema, unit, integration, recovery, and relevant conformance tests.
10. **Demonstrate operational value** — Show contribution to an end-to-end mission-thread scenario (Level 3 when claiming mission-management conformance). HTTP 200 + unit tests alone are not completion.

## Optional SPIFFE enhancement

When SPIFFE mTLS is enabled, follow the ID scheme and allow-lists in `docs/spiffe-identity.md`. The reference implementation works without it for local tests only.

## Completion Criteria

A component is not complete until contracts, state transitions, observability, error handling, automated tests, and **mission-thread contribution** (when applicable) are demonstrated.

## Reference

- `docs/MMA-001-principles.md` — mandatory rules  
- `docs/MMA-002-mission-thread-architecture.md` — cross-service mission thread / F2T2EA  
- `docs/component-taxonomy.md` — component kinds  
- `docs/standards-routing.md` — classify → external standards  
- `docs/uci-message-map.md` — UCI fields / Opaque escapes / tasking  
- `schemas/common/event-envelope.schema.json` — canonical event language  
