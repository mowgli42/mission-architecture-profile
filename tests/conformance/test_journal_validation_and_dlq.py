from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from debrief.journal import SharedEventJournal
from debrief.reconstruct import reconstruct_from_journal
from services.common.fastapi_integration import attach_outbox_dispatcher
from services.common.identity import VerifiedActorContext, resolve_verified_actor
from services.common.outbox_dispatcher import (
    InMemorySink,
    JsonlFileSink,
    OutboxDispatcher,
)
from services.common.schema_validation import (
    EventSchemaValidationError,
    build_event_schema_validator,
)


def _init_outbox_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE outbox (
                event_id TEXT PRIMARY KEY,
                payload TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending'
            );
            """
        )


def _insert_outbox_event(db_path: Path, event: dict[str, Any]) -> None:
    with sqlite3.connect(db_path) as conn:
        with conn:
            conn.execute(
                "INSERT INTO outbox (event_id, payload, status) VALUES (?, ?, 'pending');",
                (event["event_id"], json.dumps(event)),
            )


def _valid_event(
    *,
    producer: str,
    entity_type: str,
    entity_id: str,
    from_state: str,
    to_state: str,
    occurred_at: str,
    correlation_id: str,
    causation_id: str,
) -> dict[str, Any]:
    return {
        "event_id": str(uuid.uuid4()),
        "event_type": "StateTransitioned",
        "occurred_at": occurred_at,
        "producer": producer,
        "correlation_id": correlation_id,
        "causation_id": causation_id,
        "entity": {"type": entity_type, "id": entity_id},
        "transition": {"from": from_state, "to": to_state, "reason": "command_executed"},
    }


def _minimal_test_schema(tmp_path: Path) -> Path:
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "required": ["event_id", "event_type", "occurred_at", "producer", "correlation_id", "causation_id", "entity", "transition"],
        "properties": {
            "event_id": {"type": "string"},
            "event_type": {"type": "string"},
            "occurred_at": {"type": "string"},
            "producer": {"type": "string"},
            "correlation_id": {"type": "string"},
            "causation_id": {"type": "string"},
            "entity": {"type": "object", "required": ["type", "id"]},
            "transition": {"type": "object", "required": ["from", "to"]},
        },
    }
    schema_path = tmp_path / "state-transition-event.schema.json"
    schema_path.write_text(json.dumps(schema), encoding="utf-8")
    return schema_path


def test_shared_journal_merges_two_services_and_reconstructs_state(tmp_path: Path) -> None:
    task_db = tmp_path / "task.db"
    assignment_db = tmp_path / "assignment.db"
    _init_outbox_db(task_db)
    _init_outbox_db(assignment_db)

    task_sink_path = tmp_path / "sinks" / "task-service.jsonl"
    assignment_sink_path = tmp_path / "sinks" / "assignment-service.jsonl"

    mission_corr_id = str(uuid.uuid4())
    root_cmd_id = str(uuid.uuid4())

    ev1 = _valid_event(producer="task-service", entity_type="Task", entity_id="task-42", from_state="NEW", to_state="QUEUED", occurred_at="2026-11-27T20:00:01+00:00", correlation_id=mission_corr_id, causation_id=root_cmd_id)
    ev2 = _valid_event(producer="assignment-service", entity_type="Assignment", entity_id="assign-9", from_state="UNASSIGNED", to_state="ASSIGNED", occurred_at="2026-11-27T20:00:02+00:00", correlation_id=mission_corr_id, causation_id=ev1["event_id"])
    ev3 = _valid_event(producer="task-service", entity_type="Task", entity_id="task-42", from_state="QUEUED", to_state="IN_PROGRESS", occurred_at="2026-11-27T20:00:03+00:00", correlation_id=mission_corr_id, causation_id=ev2["event_id"])

    _insert_outbox_event(task_db, ev1)
    _insert_outbox_event(task_db, ev3)
    _insert_outbox_event(assignment_db, ev2)

    OutboxDispatcher(task_db, JsonlFileSink(task_sink_path), service_name="task-service").dispatch_once()
    OutboxDispatcher(assignment_db, JsonlFileSink(assignment_sink_path), service_name="assignment-service").dispatch_once()

    journal = SharedEventJournal(tmp_path / "journal" / "mission.jsonl")
    report = journal.merge_sinks([task_sink_path, assignment_sink_path])
    assert report.sources_read == 2
    assert report.events_ingested == 3
    assert report.duplicates_skipped == 0

    debrief = reconstruct_from_journal(journal, correlation_id=mission_corr_id)
    assert [e["event_id"] for e in debrief.recorded_timeline] == [ev1["event_id"], ev2["event_id"], ev3["event_id"]]
    assert debrief.causal_links == [(ev1["event_id"], ev2["event_id"]), (ev2["event_id"], ev3["event_id"])]
    assert debrief.reconstructed_entities["Task:task-42"].current_state == "IN_PROGRESS"
    assert debrief.analytical_commentary == []


def test_malformed_event_rejected_by_schema_validator_and_quarantined(tmp_path: Path) -> None:
    db_path = tmp_path / "schema_test.db"
    _init_outbox_db(db_path)
    schema_path = _minimal_test_schema(tmp_path)
    validator = build_event_schema_validator(schema_path)

    bad_event = {"event_id": str(uuid.uuid4()), "event_type": "StateTransitioned", "occurred_at": datetime.now(timezone.utc).isoformat(), "producer": "rogue-service"}
    good_event = _valid_event(producer="task-service", entity_type="Task", entity_id="task-88", from_state="NEW", to_state="ACTIVE", occurred_at=datetime.now(timezone.utc).isoformat(), correlation_id=str(uuid.uuid4()), causation_id=str(uuid.uuid4()))

    _insert_outbox_event(db_path, bad_event)
    _insert_outbox_event(db_path, good_event)

    sink = InMemorySink()
    dispatcher = OutboxDispatcher(db_path=db_path, sink=sink, service_name="task-service", validator=validator)
    published = dispatcher.dispatch_once()
    assert published == 1
    assert len(sink.events) == 1
    assert dispatcher.dead_letter_count() == 1


def test_bounded_retry_quarantines_failing_event_without_blocking_later_events(tmp_path: Path) -> None:
    db_path = tmp_path / "dlq_test.db"
    _init_outbox_db(db_path)

    class SelectiveFailingSink:
        def __init__(self, poison_event_id: str) -> None:
            self.poison_event_id = poison_event_id
            self.delivered: list[dict[str, Any]] = []

        def publish(self, event: dict[str, Any]) -> None:
            if event["event_id"] == self.poison_event_id:
                raise RuntimeError("Downstream rejected poison payload")
            self.delivered.append(event)

    poison = _valid_event(producer="task-service", entity_type="Task", entity_id="task-bad", from_state="NEW", to_state="ACTIVE", occurred_at="2026-11-27T20:10:00+00:00", correlation_id=str(uuid.uuid4()), causation_id=str(uuid.uuid4()))
    healthy = _valid_event(producer="task-service", entity_type="Task", entity_id="task-good", from_state="NEW", to_state="ACTIVE", occurred_at="2026-11-27T20:10:01+00:00", correlation_id=str(uuid.uuid4()), causation_id=str(uuid.uuid4()))

    _insert_outbox_event(db_path, poison)
    _insert_outbox_event(db_path, healthy)

    app = FastAPI()
    sink = SelectiveFailingSink(poison_event_id=poison["event_id"])
    dispatcher = attach_outbox_dispatcher(app, db_path=db_path, sink=sink, service_name="task-service", max_attempts=3, enforce_schema=False)

    assert dispatcher.dispatch_once() == 1
    assert dispatcher.pending_count() == 1
    assert dispatcher.dispatch_once() == 0
    assert dispatcher.dispatch_once() == 0
    assert dispatcher.dead_letter_count() == 1

    with TestClient(app) as client:
        health = client.get("/health/outbox").json()
        assert health["dead_letter_events"] == 1
        assert health["status"] == "degraded"


def test_verified_actor_context_enforces_trusted_boundary() -> None:
    app = FastAPI()

    @app.post("/commands/test")
    def run_cmd(actor: VerifiedActorContext = Depends(resolve_verified_actor)):
        return {"actor": actor.to_event_actor()}

    with TestClient(app) as client:
        unauth = client.post("/commands/test")
        assert unauth.status_code == 401

        authed = client.post("/commands/test", headers={"X-Verified-Actor-Id": "agent:mission-planner-01", "X-Verified-Actor-Kind": "ai_agent"})
        assert authed.status_code == 200
        assert authed.json()["actor"]["kind"] == "ai_agent"
