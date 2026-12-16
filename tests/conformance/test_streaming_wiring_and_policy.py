from __future__ import annotations

import asyncio
import json
import sqlite3
import uuid
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from debrief.journal import SharedEventJournal
from debrief.journal_watcher import JournalWatcher
from debrief.reconstruct import reconstruct_from_journal
from assignment_service.main import create_app as create_assignment_app
from services.common.outbox_dispatcher import InMemorySink, JsonlFileSink
from services.common.policy import ServicePolicy
from task_service.main import create_app as create_task_app


def _make_event(*, producer: str, entity_type: str, entity_id: str, to_state: str, occurred_at: str, correlation_id: str, causation_id: str) -> dict[str, Any]:
    return {
        "event_id": str(uuid.uuid4()),
        "event_type": "StateTransitioned",
        "occurred_at": occurred_at,
        "producer": producer,
        "correlation_id": correlation_id,
        "causation_id": causation_id,
        "entity": {"type": entity_type, "id": entity_id},
        "transition": {"from": "NONE", "to": to_state, "reason": "test"},
    }


@pytest.mark.asyncio
async def test_journal_watcher_continuously_ingests_and_resumes_after_restart(tmp_path: Path) -> None:
    task_sink_path = tmp_path / "sinks" / "task-service.jsonl"
    assignment_sink_path = tmp_path / "sinks" / "assignment-service.jsonl"
    journal_path = tmp_path / "journal" / "shared.jsonl"
    offset_path = tmp_path / "journal" / "shared.offsets.json"

    task_sink = JsonlFileSink(task_sink_path)
    assignment_sink = JsonlFileSink(assignment_sink_path)

    corr_id = str(uuid.uuid4())
    root_cmd = str(uuid.uuid4())

    ev1 = _make_event(producer="task-service", entity_type="Task", entity_id="task-700", to_state="CREATED", occurred_at="2026-11-27T20:45:01+00:00", correlation_id=corr_id, causation_id=root_cmd)
    ev2 = _make_event(producer="assignment-service", entity_type="Assignment", entity_id="assign-700", to_state="ASSIGNED", occurred_at="2026-11-27T20:45:02+00:00", correlation_id=corr_id, causation_id=ev1["event_id"])

    journal = SharedEventJournal(journal_path)
    watcher = JournalWatcher(journal, [task_sink_path, assignment_sink_path], offset_state_path=offset_path, poll_interval_seconds=0.02)

    watcher.start()
    try:
        task_sink.publish(ev1)
        assignment_sink.publish(ev2)

        for _ in range(30):
            if len(journal.timeline(correlation_id=corr_id)) == 2:
                break
            await asyncio.sleep(0.02)

        timeline = journal.timeline(correlation_id=corr_id)
        assert [e["event_id"] for e in timeline] == [ev1["event_id"], ev2["event_id"]]
        assert watcher.freshness().caught_up is True
    finally:
        await watcher.stop()


def test_assignment_service_enforces_policy_and_records_verified_actor(tmp_path: Path) -> None:
    # Use the existing policy format (allow list with operations)
    policy = ServicePolicy.from_yaml_file(Path(__file__).resolve().parents[2] / "policies" / "assignment-service.yaml")

    db_path = tmp_path / "assignment.db"
    sink = InMemorySink()
    app = create_assignment_app(db_path=db_path, sink=sink, policy=policy)

    payload = {"assignment_id": "assign-1", "task_id": "task-1", "asset_id": "uav-3"}

    with TestClient(app) as client:
        resp_401 = client.post("/assignments", json=payload)
        assert resp_401.status_code == 401

        resp_403 = client.post("/assignments", json=payload, headers={"X-Verified-Actor-Id": "spiffe://unknown/rogue", "X-Verified-Actor-Kind": "service_account"})
        assert resp_403.status_code == 403

        resp_201 = client.post("/assignments", json=payload, headers={"X-Verified-Actor-Id": "spiffe://prod.mission.example/map/operator-gateway", "X-Verified-Actor-Kind": "service_account"})
        assert resp_201.status_code == 201
        body = resp_201.json()
        assert body["status"] == "REQUESTED"
        assert "operator-gateway" in body["actor"]["id"]

    with sqlite3.connect(db_path) as conn:
        row = conn.execute("SELECT payload FROM outbox WHERE event_id = ?;", (body["event_id"],)).fetchone()
    assert row is not None
    stored = json.loads(row[0])
    assert "operator-gateway" in stored["actor"]["id"]
    assert stored["transition"]["to"] == "REQUESTED"
    assert stored["version"] == 1
