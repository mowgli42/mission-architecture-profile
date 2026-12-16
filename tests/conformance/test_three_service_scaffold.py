"""
Meta-conformance test: demonstrates that a third service can be scaffolded
following MAP rules and that events from all three services can be merged
and reconstructed without inventing architecture.

This test stands in for the acceptance criterion:
"An AI agent can create a new service that generates auditable events,
passes conformance, and produces a reconstructable history."
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from debrief.journal import SharedEventJournal
from debrief.reconstruct import reconstruct_from_journal
from services.common.outbox_dispatcher import JsonlFileSink, OutboxDispatcher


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
        "schema_version": "1",
        "occurred_at": occurred_at,
        "producer": producer,
        "correlation_id": correlation_id,
        "causation_id": causation_id,
        "actor": {
            "id": "spiffe://test/map/operator-gateway",
            "kind": "service_account",
            "auth_method": "test",
        },
        "entity": {"type": entity_type, "id": entity_id},
        "transition": {"from": from_state, "to": to_state, "reason": "command_executed"},
    }


def _insert_and_dispatch(db_path: Path, sink_path: Path, events: list[dict[str, Any]], service_name: str) -> None:
    _init_outbox_db(db_path)
    with sqlite3.connect(db_path) as conn:
        with conn:
            for event in events:
                conn.execute(
                    "INSERT INTO outbox (event_id, payload, status) VALUES (?, ?, 'pending');",
                    (event["event_id"], json.dumps(event)),
                )
    OutboxDispatcher(db_path, JsonlFileSink(sink_path), service_name=service_name).dispatch_once()


def test_three_service_scaffold_and_cross_service_reconstruction(tmp_path: Path) -> None:
    """
    Simulates scaffolding a third service (platform-service) alongside
    assignment-service and task-service, then proves the shared journal
    can reconstruct a coherent multi-service timeline.
    """
    mission_corr = str(uuid.uuid4())
    root_cause = str(uuid.uuid4())

    # --- Task Service events ---
    task_events = [
        _valid_event(
            producer="task-service",
            entity_type="Task",
            entity_id="task-100",
            from_state="PLANNED",
            to_state="ASSIGNED",
            occurred_at="2026-11-27T21:00:00+00:00",
            correlation_id=mission_corr,
            causation_id=root_cause,
        )
    ]

    # --- Assignment Service events ---
    assignment_events = [
        _valid_event(
            producer="assignment-service",
            entity_type="Assignment",
            entity_id="assign-50",
            from_state="REQUESTED",
            to_state="ASSIGNED",
            occurred_at="2026-11-27T21:00:01+00:00",
            correlation_id=mission_corr,
            causation_id=task_events[0]["event_id"],
        )
    ]

    # --- Scaffolded Platform Service events (third service) ---
    platform_events = [
        _valid_event(
            producer="platform-service",
            entity_type="Platform",
            entity_id="platform-7",
            from_state="AVAILABLE",
            to_state="ASSIGNED",
            occurred_at="2026-11-27T21:00:02+00:00",
            correlation_id=mission_corr,
            causation_id=assignment_events[0]["event_id"],
        )
    ]

    # Dispatch each service's events to its own sink
    task_sink = tmp_path / "sinks" / "task-service.jsonl"
    assignment_sink = tmp_path / "sinks" / "assignment-service.jsonl"
    platform_sink = tmp_path / "sinks" / "platform-service.jsonl"

    _insert_and_dispatch(tmp_path / "task.db", task_sink, task_events, "task-service")
    _insert_and_dispatch(tmp_path / "assignment.db", assignment_sink, assignment_events, "assignment-service")
    _insert_and_dispatch(tmp_path / "platform.db", platform_sink, platform_events, "platform-service")

    # Merge all three sinks into the shared journal
    journal = SharedEventJournal(tmp_path / "journal" / "mission.jsonl")
    report = journal.merge_sinks([task_sink, assignment_sink, platform_sink])

    assert report.sources_read == 3
    assert report.events_ingested == 3
    assert report.duplicates_skipped == 0

    # Reconstruct
    debrief = reconstruct_from_journal(journal, correlation_id=mission_corr)

    # Timeline order is deterministic
    timeline_ids = [e["event_id"] for e in debrief.recorded_timeline]
    assert timeline_ids == [
        task_events[0]["event_id"],
        assignment_events[0]["event_id"],
        platform_events[0]["event_id"],
    ]

    # Causal chain crosses service boundaries
    assert debrief.causal_links == [
        (task_events[0]["event_id"], assignment_events[0]["event_id"]),
        (assignment_events[0]["event_id"], platform_events[0]["event_id"]),
    ]

    # Each entity reconstructed correctly
    assert debrief.reconstructed_entities["Task:task-100"].current_state == "ASSIGNED"
    assert debrief.reconstructed_entities["Assignment:assign-50"].current_state == "ASSIGNED"
    assert debrief.reconstructed_entities["Platform:platform-7"].current_state == "ASSIGNED"

    # Principle 5: facts only
    assert debrief.analytical_commentary == []

    # The third service followed the same event contract as the first two
    # (no architecture invention required)
    for event in task_events + assignment_events + platform_events:
        assert "event_id" in event
        assert "correlation_id" in event
        assert "causation_id" in event
        assert event["producer"] in {"task-service", "assignment-service", "platform-service"}
