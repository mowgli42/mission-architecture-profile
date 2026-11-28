# Outbox Dispatcher & Reliable Publication

## 1. Atomic Write vs. Asynchronous Publish
MAP services separate **state commitment** from **event distribution**:
1. **Atomic Write (Synchronous):** When a service accepts a command, it writes the updated domain entity and the corresponding `state-transition-event` row into its local SQLite `outbox` table inside **one database transaction**. If the transaction fails, neither state nor event exists.
2. **Asynchronous Publish (Background):** `OutboxDispatcher` polls `outbox WHERE status = 'pending'` in insertion order (`rowid ASC`), hands each payload to the configured `EventSink`, and marks the row `status = 'published'` only after the sink acknowledges receipt.

The `outbox` table + authoritative domain tables remain the sole source of truth. The dispatcher holds no durable state of its own.

## 2. At-Least-Once Delivery vs. Exactly-Once Trade-Off
Distributed dual-writes across SQLite and an external sink cannot guarantee true exactly-once network delivery without a two-phase commit coordinator. MAP chooses **at-least-once publication paired with idempotent consumer deduplication**:
- **Dispatcher guarantee:** Every committed outbox row is delivered at least once. A crash between `sink.publish()` and `UPDATE outbox SET status = 'published'` causes the row to be re-sent on restart.
- **Consumer expectation:** Downstream consumers and event journals **must deduplicate by `event_id`** (UUIDv4). Both `InMemorySink` and `JsonlFileSink` enforce `event_id` idempotency out of the box.

## 3. Observing Unpublished Events (Operators & AI Agents)
In alignment with **Principle 4 (No ambiguous health)**, publication lag is exposed separately from process liveness:
- **HTTP Health Endpoint:** `GET /health/outbox` reports `pending_events` and `freshness` (`caught_up` vs. `lagging`).
- **Direct SQL Inspection:** Operators or diagnostic agents can query `SELECT event_id, attempts, last_error FROM outbox WHERE status = 'pending';` to distinguish transient backpressure from malformed payloads.
- **Structured Logs:** Every publish attempt emits `service`, `event_id`, `correlation_id`, `causation_id`, and `attempt`.

## 4. Failure Modes and Recovery

| Failure Mode | System Behavior | Recovery Mechanism |
| :--- | :--- | :--- |
| **Crash after DB commit, before publish** | Row remains `status = 'pending'` in SQLite WAL. | On startup, `OutboxDispatcher.run_forever()` immediately runs `dispatch_once()` before sleeping. |
| **Crash after sink handoff, before DB ack** | Row remains `status = 'pending'`; sink already has the event. | Dispatcher replays the row on restart; consumer deduplicates via `event_id`. |
| **Transient sink / broker outage** | Exception is caught; `attempts` increments and `last_error` is recorded while `status` stays `'pending'`. | Next polling tick retries in FIFO order without dropping events. |
