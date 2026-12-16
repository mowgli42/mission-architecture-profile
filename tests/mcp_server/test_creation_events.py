import json
import sqlite3

from fastapi.testclient import TestClient

from map_mcp.tools import validate_state_transition_event
from services.common.outbox_dispatcher import JsonlFileSink

GATEWAY = {"X-Verified-Actor-Id": "spiffe://prod.mission.example/map/operator-gateway"}


def _creation_event(tmp_path) -> dict:
    """The real event the task service writes to its outbox on create (from="NONE")."""
    from task_service.main import create_app

    db = tmp_path / "task.db"
    with TestClient(create_app(db_path=db, sink=JsonlFileSink(tmp_path / "task.jsonl"))) as c:
        assert c.post("/tasks", json={"task_id": "t-create", "title": "x"}, headers=GATEWAY).status_code == 201
    with sqlite3.connect(db) as conn:
        (payload,) = conn.execute("SELECT payload FROM outbox").fetchone()
    event = json.loads(payload)
    assert event["transition"]["from"] == "NONE"
    return event


def test_creation_event_into_initial_state_is_valid(tmp_path):
    res = validate_state_transition_event(json.dumps(_creation_event(tmp_path)), service_name="task")
    assert res["ok"] is True
    assert res["schema_valid"] is True
    assert res["transition_valid"] is True
    assert res["valid"] is True
    assert res["transition_detail"]["reason_code"] is None


def test_creation_event_into_other_state_is_rejected(tmp_path):
    event = _creation_event(tmp_path)
    event["transition"]["to"] = "ASSIGNED"
    res = validate_state_transition_event(json.dumps(event), service_name="task")
    assert res["ok"] is True
    assert res["transition_valid"] is False
    assert res["valid"] is False
    assert res["transition_detail"]["reason_code"] == "NOT_INITIAL_STATE"
    assert res["transition_detail"]["allowed_targets"] == ["PLANNED"]
