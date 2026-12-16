# Platform Service

## Responsibility
Owns platform availability and status. Authoritative for platform state. Does not modify task or assignment authoritative data.

## Authoritative data
`platform_id`, current state, version.

## Commands
`CreatePlatform`, `TransitionPlatform` — validate expected version and state transition; persist state and outbox event atomically.

## Queries
`get_platform`

## Events
`StateTransitioned` conforming to `schemas/events/state-transition-event.schema.json`.

## State machine
Initial state: `AVAILABLE`.

```text
AVAILABLE -> ASSIGNED, UNAVAILABLE
ASSIGNED -> AVAILABLE, UNAVAILABLE
UNAVAILABLE -> AVAILABLE
```

## Persistence and recovery
SQLite transaction updates the authoritative row and inserts the event into `outbox`. Dispatcher publishes with schema enforcement enabled by default.
