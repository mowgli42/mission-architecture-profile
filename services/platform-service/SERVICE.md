# Platform Service (Scaffolded Example)

This is a minimal third service created to demonstrate that MAP scaffolding
produces a conformant service without inventing architecture.

## Responsibility
Owns platform availability and status. Authoritative for platform state.

## Authoritative data
`platform_id`, current state, version.

## Commands
`TransitionPlatform` — validated against the state machine, written atomically
with a state-transition event.

## State machine
```
AVAILABLE -> ASSIGNED, UNAVAILABLE
ASSIGNED -> AVAILABLE, UNAVAILABLE
UNAVAILABLE -> AVAILABLE
```

## Events
`PlatformStateChanged` conforming to the shared state-transition-event schema.

## Observability
Exposes the standard health, readiness, and `/health/outbox` endpoints when
wired with `attach_outbox_dispatcher`.

## Notes
This service exists primarily so the three-service meta-test can prove
cross-service reconstruction. A full implementation would follow the same
anatomy as assignment-service and task-service.
