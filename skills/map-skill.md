# Mission Architecture Engineering Skill

## Mandatory Rules

1. Every operational capability MUST have a defined service owner.
2. Every mutable entity MUST have an authoritative data owner.
3. Every stateful entity MUST have an explicit state machine.
4. All state transitions MUST be validated by the owning service.
5. All state transitions MUST generate auditable operational events matching the state-transition-event schema.
6. All commands MUST have unique identifiers.
7. All related operations MUST propagate correlation IDs and causation IDs.
8. Services MUST emit structured logs.
9. Services MUST expose health and readiness.
10. Service contracts MUST be versioned.
11. Business logic MUST NOT reside exclusively in the UI.
12. Services MUST NOT directly modify another service's authoritative data.
13. Event publication MUST be reliable and recoverable (transactional outbox or equivalent).
14. Historical mission reconstruction MUST be supported.
15. Actor identity MUST come from a verified context (VerifiedActorContext or SPIFFE peer), never from an untrusted request body.

## Before Implementing a Service

The AI MUST:

1. **Classify the component kind** using `docs/component-taxonomy.md` (sensor/device interface vs platform domain service vs **isolator** vs ordinary domain service). Complete the §6.1 checklist; do not collapse Subsystem Adapters and Isolators into a generic domain service. Do not confuse Isolator with UCI Gateway Capability or SPIFFE operator-gateway.
2. **Route to external standards** using `docs/standards-routing.md` (OMS Subsystem/Isolator sections, UCI Capability messages, AMS GRA MFA/MEL/Skills for onboard sensors, A-GRA for autonomy). List the documents you will follow before proposing MAP contracts.
3. Identify the service responsibility (and fill the matching SERVICE.md template in that doc).
4. Identify authoritative entities — and explicitly list what this component must never own.
5. Define commands, queries and events (update `schemas/` / OpenSpec before inventing new ones).
6. Define state machines and transition rules.
7. Define authorization requirements (use the policy files under `policies/` when SPIFFE is enabled). Keep **operator-gateway** (identity) distinct from **Isolator** (Mission Package external boundary).
8. Define persistence and recovery behavior.
9. Define logging and telemetry requirements.
10. Create automated conformance tests.

## Optional SPIFFE enhancement

When SPIFFE mTLS is enabled, follow the ID scheme and allow-lists in `docs/spiffe-identity.md`. The reference implementation works without it.

## Completion Criteria

A service is not complete until its contracts, state transitions, observability, error handling, and automated tests are implemented.

## Reference

See `docs/MMA-001-principles.md` for the full normative rules and the standard service anatomy.  
See `docs/component-taxonomy.md` for sensor vs platform vs Isolator distinctions (and Isolator vs UCI Gateway Capability), worked examples, and copy-paste templates for other AIs.  
See `docs/standards-routing.md` for classify → OMS / UCI / AMS GRA / A-GRA / product-standard routing.  
See `docs/uci-message-map.md` for ServiceStatus/SystemStatus/Position vs Entity/Product, Opaque/NameValuePair escapes, and sensor/strike tasking message families.
