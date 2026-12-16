"""One complete Task Service vertical slice: create → get → transition → version → schema."""

from __future__ import annotations

import json
import sqlite3
import uuid
from pathlib import Path

from fastapi.testclient import TestClient

from services.common.outbox_dispatcher import InMemorySink, OutboxDispatcher
from services.common.policy import ServicePolicy
from services.common.schema_validation import build_event_schema_validator
from task_service.main import create_app

ACTOR_HEADERS = {
    "X-Verified-Actor-Id": "spiffe://prod.mission.example/map/operator-gateway",
    "X-Verified-Actor-Kind": "service_account",
}


def test_task_vertical_slice_create_transition_and_schema_enforced(tmp_path: Path) -> None:
    db_path = tmp_path / "task.db"
    sink = InMemorySink()
    policy = ServicePolicy.from_yaml_file(
        Path(__file__).resolve().parents[2] / "policies" / "task-service.yaml"
    )
    app = create_app(db_path=db_path, sink=sink, policy=policy, enforce_schema=True)

    with TestClient(app) as client:
        created = client.post(
            "/tasks",
            json={"task_id": "t-1", "title": "patrol", "causation_id": str(uuid.uuid4())},
            headers=ACTOR_HEADERS,
        )
        assert created.status_code == 201, created.text
        assert created.json()["status"] == "PLANNED"
        assert created.json()["version"] == 1

        got = client.get("/tasks/t-1")
        assert got.status_code == 200
        assert got.json()["status"] == "PLANNED"

        bad = client.post(
            "/tasks/t-1/transitions",
            json={"to_state": "COMPLETED", "expected_version": 1},
            headers=ACTOR_HEADERS,
        )
        assert bad.status_code == 422

        conflict = client.post(
            "/tasks/t-1/transitions",
            json={"to_state": "ASSIGNED", "expected_version": 99},
            headers=ACTOR_HEADERS,
        )
        assert conflict.status_code == 409

        ok = client.post(
            "/tasks/t-1/transitions",
            json={
                "to_state": "ASSIGNED",
                "expected_version": 1,
                "reason": "resource_ready",
                "causation_id": created.json()["event_id"],
            },
            headers=ACTOR_HEADERS,
        )
        assert ok.status_code == 200, ok.text
        assert ok.json()["status"] == "ASSIGNED"
        assert ok.json()["version"] == 2

    # Force dispatch with canonical schema validator (same as default service wiring)
    published = OutboxDispatcher(
        db_path,
        sink,
        service_name="task-service",
        validator=build_event_schema_validator(),
    ).dispatch_once()
    assert published == 2
    assert len(sink.events) == 2
    for event in sink.events:
        build_event_schema_validator()(event)

    with sqlite3.connect(db_path) as conn:
        statuses = [r[0] for r in conn.execute("SELECT status FROM outbox ORDER BY rowid;").fetchall()]
    assert statuses == ["published", "published"]
