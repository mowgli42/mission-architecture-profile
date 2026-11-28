# Wiring a MAP Service

When scaffolding a new MAP service an AI agent should wire three standard primitives from `services/common/`:

1. **Outbox Dispatcher** — `attach_outbox_dispatcher(...)` so state transitions are validated and drained asynchronously, with `/health/outbox`.
2. **Default-Deny Policy Gate** — `require_authorized_actor(policy, operation)` on every mutating endpoint. Actor identity comes from `VerifiedActorContext`, never the request body.
3. **Continuous Journal Ingestion** — optional `JournalWatcher` pointed at the service’s JSONL sink for restart-safe streaming into the shared journal.

See `services/task-service/src/task_service/main.py` and `services/assignment-service/src/assignment_service/main.py` for concrete examples.
