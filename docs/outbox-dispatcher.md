# Outbox Dispatcher, Shared Journal & Service Hardening

## 1. Atomic Write vs. Asynchronous Publish
MAP services separate **state commitment** from **event distribution**:
1. **Atomic Write (Synchronous):** When a service accepts a command, it writes the updated domain entity and the corresponding `state-transition-event` row into its local SQLite `outbox` table inside **one database transaction**.
2. **Asynchronous Publish (Background):** `OutboxDispatcher` polls `outbox WHERE status = 'pending'` in insertion order (`rowid ASC`), validates the payload against `schemas/events/state-transition-event.schema.json`, hands each payload to the configured `EventSink`, and marks the row `status = 'published'` only after sink acknowledgment.

The `outbox` table + authoritative domain tables remain the sole source of truth.

## 2. At-Least-Once Delivery, Bounded Retries & Dead-Letter Quarantine
- **At-least-once delivery:** Every committed outbox row is delivered at least once; consumers deduplicate by `event_id`.
- **Runtime JSON Schema gate:** Reference services instantiate `OutboxDispatcher` with `build_event_schema_validator()`. Schema violations are non-retryable and move immediately to `status = 'dead_letter'`.
- **Bounded retries (`max_attempts`, default `5`):** Transient sink errors increment `attempts` and keep `status = 'pending'`. Once `attempts >= max_attempts`, the row transitions to `status = 'dead_letter'` with `dead_lettered_at` and `last_error` populated so a single poison message never stalls subsequent events.

## 3. Observing Outbox & Dead-Letter Health
`GET /health/outbox` reports:
- `pending_events` and `freshness` (`caught_up` vs. `lagging`)
- `dead_letter_events` and `status` (`healthy` vs. `degraded`)

## 4. Pointing the Shared Event Journal at Service Sinks
Each service writes to its own `JsonlFileSink`. The `SharedEventJournal` is a read-side merge only:

```python
from debrief.journal import SharedEventJournal
from debrief.reconstruct import reconstruct_from_journal

journal = SharedEventJournal("var/journal/shared-events.jsonl")
journal.merge_sinks([
    "var/sinks/task-service.jsonl",
    "var/sinks/assignment-service.jsonl",
])
debrief = reconstruct_from_journal(journal, correlation_id="...")
```

## 5. Trusted Identity Boundary
Command endpoints must inject `actor: VerifiedActorContext = Depends(resolve_verified_actor)` and record `actor.to_event_actor()` inside the event payload. Do not accept actor identity from the request body.
