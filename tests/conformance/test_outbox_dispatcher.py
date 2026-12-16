from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from services.common.fastapi_integration import attach_outbox_dispatcher
from services.common.outbox_dispatcher import (
    InMemorySink,
    JsonlFileSink,
    OutboxDispatcher,
)


def _init_service_db(db_path: Path) -> None:
    """Creates minimal authoritative state + transactional outbox tables."""
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE tasks (
                task_id TEXT PRIMARY KEY,
                status TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE outbox (
                event_id TEXT PRIMARY KEY,
                payload TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending'
            );
            """
        )


def _make_state_transition_event(
    *,
    entity_id: str,
    from_state: str,
    to_state: str,
    correlation_id: str,
    causation_id: str,
) -> dict[str, Any]:
    """Builds an event conforming to schemas/events/state-transition-event.schema.json."""
    return {
        "event_id": str(uuid.uuid4()),
        "event_type": "StateTransitioned",
        "schema_version": "1",
        "occurred_at": datetime.now(timezone.utc).isoformat(),
        "producer": "task-service",
        "correlation_id": correlation_id,
        "causation_id": causation_id,
        "actor": {
            "id": "spiffe://prod.mission.example/map/operator-gateway",
            "kind": "service_account",
            "auth_method": "test",
        },
        "entity": {
            "type": "Task",
            "id": entity_id,
        },
        "transition": {
            "from": from_state,
            "to": to_state,
            "reason": "operator_command_accepted",
        },
        "version": 1,
    }


def _execute_atomic_command(
    db_path: Path,
    *,
    task_id: str,
    new_status: str,
    correlation_id: str,
    causation_id: str,
) -> dict[str, Any]:
    """Simulates a service command handler persisting state + outbox row atomically."""
    event = _make_state_transition_event(
        entity_id=task_id,
        from_state="CREATED",
        to_state=new_status,
        correlation_id=correlation_id,
        causation_id=causation_id,
    )
    with sqlite3.connect(db_path) as conn:
        with conn:  # Single atomic SQLite transaction
            conn.execute(
                "INSERT INTO tasks (task_id, status) VALUES (?, ?);",
                (task_id, new_status),
            )
            conn.execute(
                "INSERT INTO outbox (event_id, payload, status) VALUES (?, ?, 'pending');",
                (event["event_id"], json.dumps(event)),
            )
    return event


class CrashBeforeAckSink:
    """
    Simulates a crash/timeout AFTER the downstream sink receives the event
    or BEFORE the dispatcher can mark the outbox row as published.
    """

    def __init__(self, downstream: InMemorySink, *, fail_times: int = 1) -> None:
        self.downstream = downstream
        self.fail_times = fail_times
        self.calls = 0

    def publish(self, event: dict[str, Any]) -> None:
        self.calls += 1
        if self.calls <= self.fail_times:
            # Simulate handoff occurring right before process crash / ack timeout
            self.downstream.publish(event)
            raise RuntimeError("Simulated process crash before outbox ack")
        self.downstream.publish(event)


class FailingSink:
    """Always fails delivery to verify pending retention and retry safety."""

    def publish(self, event: dict[str, Any]) -> None:
        raise ConnectionError("Simulated broker outage")


def test_crash_recovery_publishes_and_deduplicates_on_restart(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO")
    db_path = tmp_path / "task_service.db"
    _init_service_db(db_path)

    correlation_id = str(uuid.uuid4())
    causation_id = str(uuid.uuid4())

    # (a) Accept command: authoritative state + outbox row written atomically
    event = _execute_atomic_command(
        db_path,
        task_id="task-101",
        new_status="ACTIVE",
        correlation_id=correlation_id,
        causation_id=causation_id,
    )

    downstream_sink = InMemorySink(deduplicate=True)
    crashing_sink = CrashBeforeAckSink(downstream_sink, fail_times=1)

    # (b) First dispatcher instance crashes before marking row published
    dispatcher_v1 = OutboxDispatcher(
        db_path=db_path,
        sink=crashing_sink,
        service_name="task-service",
    )
    published_before_crash = dispatcher_v1.dispatch_once()
    assert published_before_crash == 0
    assert dispatcher_v1.pending_count() == 1

    # (c) Restart dispatcher (new process instance pointing at same SQLite DB & sink)
    dispatcher_v2 = OutboxDispatcher(
        db_path=db_path,
        sink=crashing_sink,
        service_name="task-service",
    )
    published_after_restart = dispatcher_v2.dispatch_once()

    # (d) Event is marked published and delivered effectively once via consumer dedup
    assert published_after_restart == 1
    assert dispatcher_v2.pending_count() == 0
    assert len(downstream_sink.events) == 1
    assert downstream_sink.events[0]["event_id"] == event["event_id"]

    # Verify structured correlation/causation logging was emitted
    published_records = [
        r for r in caplog.records if r.getMessage() == "Outbox event published"
    ]
    assert len(published_records) == 1
    assert getattr(published_records[0], "correlation_id") == correlation_id
    assert getattr(published_records[0], "causation_id") == causation_id


def test_failed_publish_leaves_row_pending_for_retry(tmp_path: Path) -> None:
    db_path = tmp_path / "assignment_service.db"
    _init_service_db(db_path)

    event = _execute_atomic_command(
        db_path,
        task_id="task-202",
        new_status="ASSIGNED",
        correlation_id=str(uuid.uuid4()),
        causation_id=str(uuid.uuid4()),
    )

    # Attempt 1: sink is down -> row must remain 'pending' with incremented attempts
    failing_dispatcher = OutboxDispatcher(
        db_path=db_path,
        sink=FailingSink(),
        service_name="assignment-service",
    )
    assert failing_dispatcher.dispatch_once() == 0
    assert failing_dispatcher.pending_count() == 1

    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT status, attempts, last_error FROM outbox WHERE event_id = ?;",
            (event["event_id"],),
        ).fetchone()
    assert row == ("pending", 1, "Simulated broker outage")

    # Attempt 2: sink recovers -> retry succeeds and drains the pending row
    jsonl_sink = JsonlFileSink(tmp_path / "journal.jsonl")
    recovered_dispatcher = OutboxDispatcher(
        db_path=db_path,
        sink=jsonl_sink,
        service_name="assignment-service",
    )
    assert recovered_dispatcher.dispatch_once() == 1
    assert recovered_dispatcher.pending_count() == 0


def test_fastapi_lifespan_starts_and_drains_dispatcher(tmp_path: Path) -> None:
    db_path = tmp_path / "fastapi_service.db"
    _init_service_db(db_path)

    _execute_atomic_command(
        db_path,
        task_id="task-303",
        new_status="COMPLETED",
        correlation_id=str(uuid.uuid4()),
        causation_id=str(uuid.uuid4()),
    )

    app = FastAPI()
    sink = InMemorySink()
    attach_outbox_dispatcher(
        app,
        db_path=db_path,
        sink=sink,
        service_name="task-service",
        poll_interval_seconds=0.05,
    )

    with TestClient(app) as client:
        resp = client.get("/health/outbox")
        assert resp.status_code == 200
        assert resp.json()["pending_events"] == 0
        assert resp.json()["freshness"] == "caught_up"

    assert len(sink.events) == 1
