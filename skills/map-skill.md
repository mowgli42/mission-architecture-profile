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

1. Identify the service responsibility.
2. Identify authoritative entities.
3. Define commands, queries and events.
4. Define state machines and transition rules.
5. Define authorization requirements (use the policy files under `policies/` when SPIFFE is enabled).
6. Define persistence and recovery behavior.
7. Define logging and telemetry requirements.
8. Create automated conformance tests.

## Optional SPIFFE enhancement

When SPIFFE mTLS is enabled, follow the ID scheme and allow-lists in `docs/spiffe-identity.md`. The reference implementation works without it.

## Completion Criteria

A service is not complete until its contracts, state transitions, observability, error handling, and automated tests are implemented.

## Reference

See `docs/MMA-001-principles.md` for the full normative rules and the standard service anatomy.
