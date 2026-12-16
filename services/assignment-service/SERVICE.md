# Assignment Service

## Responsibility
Owns assignment lifecycle and authoritative assignment records. It does not modify another service's authoritative data.

## Authoritative data
`assignment_id`, mission association, resource association, assignee association, assignment role (`PRIMARY` or `SUPPORTING`), current state, and version.

## Commands
`TransitionAssignment`: validate expected version and state transition; persist state and outbox event atomically. Every command has `command_id`, `correlation_id`, `causation_id`, actor, reason code and timestamp.

## Queries
`get_assignment` and `list_assignment_events` (reference API exposes current record; event history is stored in outbox).

## Events
`StateTransitioned` (entity type `Assignment`), conforming to `schemas/events/state-transition-event.schema.json`.

## State machine
Initial state: `REQUESTED`.

```text
REQUESTED -> ASSIGNED, CANCELLED
ASSIGNED -> RELEASED, CANCELLED
RELEASED -> (terminal)
CANCELLED -> (terminal)
```

## Lifecycle and observability
`/health`, `/readiness`, `/status`, `/capabilities`, `/dependencies`, `/version`, and `/metrics` are exposed. Structured logs carry service, entity, command, correlation and causation identifiers.

## Persistence and recovery
SQLite transaction updates the authoritative row and inserts the event into `outbox`. A publisher may deliver outbox rows later; delivery is at-least-once and consumers must deduplicate by `event_id`.
