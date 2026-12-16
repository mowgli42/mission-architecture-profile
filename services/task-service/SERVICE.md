# Task Service

## Responsibility
Owns task lifecycle and authoritative task records. It does not modify another service's authoritative data.

## Authoritative data
`task_id`, mission association, current state, and version.

## Commands
`TransitionTask`: validate expected version and state transition; persist state and outbox event atomically. Every command has `command_id`, `correlation_id`, `causation_id`, actor, reason code and timestamp.

## Queries
`get_task` and `list_task_events` (reference API exposes current record; event history is stored in outbox).

## Events
`StateTransitioned` (entity type `Task`), conforming to `schemas/events/state-transition-event.schema.json`.

## State machine
Initial state: `PLANNED`.

```text
PLANNED -> ASSIGNED, CANCELLED
ASSIGNED -> ACCEPTED, CANCELLED
ACCEPTED -> IN_PROGRESS, CANCELLED
IN_PROGRESS -> COMPLETED, BLOCKED, CANCELLED
BLOCKED -> IN_PROGRESS, CANCELLED
COMPLETED -> (terminal)
CANCELLED -> (terminal)
```

## Lifecycle and observability
`/health`, `/readiness`, `/status`, `/capabilities`, `/dependencies`, `/version`, and `/metrics` are exposed. Structured logs carry service, entity, command, correlation and causation identifiers.

## Persistence and recovery
SQLite transaction updates the authoritative row and inserts the event into `outbox`. A publisher may deliver outbox rows later; delivery is at-least-once and consumers must deduplicate by `event_id`.
