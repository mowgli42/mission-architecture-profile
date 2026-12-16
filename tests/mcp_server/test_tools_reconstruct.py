import json

from map_mcp.tools import reconstruct_entity


def test_reconstruct_entity_version_gap():
    events = [{
        "event_id": "1", "event_type": "StateTransitioned", "schema_version": "1.0",
        "occurred_at": "2026-12-01T00:00:00Z", "producer": "task-service", "correlation_id": "c1",
        "actor": {"id": "op", "kind": "human_operator", "auth_method": "test"},
        "entity": {"type": "Task", "id": "e1"}, "transition": {"from": "PLANNED", "to": "ASSIGNED"},
        "version": 2,
    }]
    res = reconstruct_entity("e1", json.dumps(events))
    assert res["evidence"]["incomplete"] is True
    assert res["evidence"]["version_gaps"]

def test_reconstruct_entity_events_not_list():
    res = reconstruct_entity("e1", json.dumps({}))
    assert res["error"]["code"] == "INVALID_INPUT"

def test_reconstruct_entity_list_of_non_objects():
    res = reconstruct_entity("e1", json.dumps(["x"]))
    assert res["error"]["code"] == "INVALID_INPUT"

def test_reconstruct_entity_bad_as_of():
    res = reconstruct_entity("e1", json.dumps([]), as_of="bad")
    assert res["error"]["code"] == "INVALID_INPUT"

def test_reconstruct_entity_unknown_entity():
    res = reconstruct_entity("missing", json.dumps([]))
    assert res["entity"] is None
