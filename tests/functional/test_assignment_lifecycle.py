from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, scenario, then, when

from assignment_service.main import create_app
from services.common.outbox_dispatcher import InMemorySink
from services.common.policy import ServicePolicy

_POLICY = ServicePolicy.from_yaml_file(
    Path(__file__).resolve().parents[2] / "policies" / "assignment-service.yaml"
)
_HEADERS = {
    "X-Verified-Actor-Id": "spiffe://prod.mission.example/map/operator-gateway",
    "X-Verified-Actor-Kind": "service_account",
}


@scenario("assignment_lifecycle.feature", "Successful assignment transition")
def test_successful_assignment_transition() -> None:
    """Exercise REQUESTED → ASSIGNED with atomic StateTransitioned event."""


@given("an assignment in REQUESTED state", target_fixture="assignment_ctx")
def assignment_in_requested(tmp_path: Path) -> dict[str, Any]:
    db_path = tmp_path / "assignment.db"
    sink = InMemorySink()
    app = create_app(db_path=db_path, sink=sink, policy=_POLICY)
    client = TestClient(app)
    assignment_id = "assign-functional-1"
    payload = {
        "assignment_id": assignment_id,
        "task_id": "task-1",
        "asset_id": "uav-1",
    }
    resp = client.post("/assignments", json=payload, headers=_HEADERS)
    assert resp.status_code == 201
    assert resp.json()["status"] == "REQUESTED"
    return {
        "client": client,
        "db_path": db_path,
        "assignment_id": assignment_id,
        "transition_response": None,
    }


@when("a valid TransitionAssignment command to ASSIGNED is accepted")
def accept_transition(assignment_ctx: dict[str, Any]) -> None:
    client = assignment_ctx["client"]
    assignment_id = assignment_ctx["assignment_id"]
    resp = client.post(
        f"/assignments/{assignment_id}/transitions",
        json={"to_state": "ASSIGNED", "expected_version": 1},
        headers=_HEADERS,
    )
    assert resp.status_code == 200
    assignment_ctx["transition_response"] = resp.json()


@then("the assignment status becomes ASSIGNED")
def status_assigned(assignment_ctx: dict[str, Any]) -> None:
    body = assignment_ctx["transition_response"]
    assert body is not None
    assert body["status"] == "ASSIGNED"


@then(
    parsers.parse(
        "a StateTransitioned event for entity type {entity_type} is written in the same transaction"
    )
)
def event_written_same_transaction(assignment_ctx: dict[str, Any], entity_type: str) -> None:
    db_path = assignment_ctx["db_path"]
    assignment_id = assignment_ctx["assignment_id"]
    event_id = assignment_ctx["transition_response"]["event_id"]

    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT status FROM assignments WHERE assignment_id = ?;",
            (assignment_id,),
        ).fetchone()
        assert row is not None and row[0] == "ASSIGNED"

        outbox = conn.execute(
            "SELECT payload FROM outbox WHERE event_id = ?;",
            (event_id,),
        ).fetchone()
    assert outbox is not None
    event = json.loads(outbox[0])
    assert event["event_type"] == "StateTransitioned"
    assert event["entity"]["type"] == entity_type
    assert event["entity"]["id"] == assignment_id
    assert event["transition"]["from"] == "REQUESTED"
    assert event["transition"]["to"] == "ASSIGNED"