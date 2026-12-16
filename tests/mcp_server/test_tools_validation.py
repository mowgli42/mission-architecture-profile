import json

from map_mcp.tools import (
    validate_actor,
    validate_state_transition_event,
    validate_transition,
)


def test_allowed_transition():
    res = validate_transition("task", "PLANNED", "ASSIGNED")
    assert res["valid"] is True

def test_disallowed_transition():
    res = validate_transition("task", "COMPLETED", "PLANNED")
    assert res["valid"] is False
    assert res["reason_code"] == "NOT_ALLOWED"

def test_unknown_current_state():
    res = validate_transition("task", "FLYING", "ASSIGNED")
    assert res["ok"] is True
    assert res["valid"] is False
    assert res["reason_code"] == "UNKNOWN_CURRENT_STATE"

def test_unknown_target_state():
    res = validate_transition("task", "PLANNED", "FLYING")
    assert res["valid"] is False
    assert res["reason_code"] == "UNKNOWN_TARGET_STATE"

def test_name_over_128_chars():
    long_name = "x" * 129
    res = validate_transition(long_name, "PLANNED", "ASSIGNED")
    assert res["error"]["code"] == "PAYLOAD_TOO_LARGE"

def test_validate_actor_missing_auth_method():
    actor = {"id": "a", "kind": "human_operator"}
    res = validate_actor(json.dumps(actor))
    assert res["ok"] is True
    assert res["valid"] is False
    assert res["error_detail"]

def test_validate_actor_valid():
    actor = {"id": "a", "kind": "human_operator", "auth_method": "mtls-svid"}
    res = validate_actor(json.dumps(actor))
    assert res["valid"] is True

def test_validate_state_transition_event():
    schema = {
        "event_id": "123e4567-e89b-12d3-a456-426614174000",
        "event_type": "StateTransitioned",
        "schema_version": "1",
        "occurred_at": "2025-01-01T00:00:00Z",
        "producer": "task",
        "correlation_id": "c1",
        "actor": {"id": "a", "kind": "human_operator", "auth_method": "mtls-svid"},
        "entity": {"type": "Task", "id": "t1"},
        "transition": {"from": "PLANNED", "to": "ASSIGNED"}
    }
    res = validate_state_transition_event(json.dumps(schema), "task")
    assert res["schema_valid"] is True
    assert res["transition_valid"] is True
    schema["transition"] = {"from": "COMPLETED", "to": "PLANNED"}
    res3 = validate_state_transition_event(json.dumps(schema), "task")
    assert res3["transition_valid"] is False
    res4 = validate_state_transition_event(json.dumps(schema), None)
    assert res4["transition_valid"] is None
    res5 = validate_state_transition_event(json.dumps(schema), "mission")
    assert res5["error"]["code"] == "UNKNOWN_SERVICE"
    assert res["format_checked"] is False
