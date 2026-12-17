import pytest
from map_mcp.live_tools import set_upstream_client, get_task, get_assignment, preflight_transition
from map_mcp.upstream import UpstreamClient
from map_mcp.live_config import LiveConfig

@pytest.fixture
def live_inprocess_client(assignment_client, task_client, platform_client):
    cfg = LiveConfig(mode="loopback", assignment_url="http://test", task_url="http://test", platform_url="http://test")
    uc = UpstreamClient(cfg, {"assignment": assignment_client, "task": task_client, "platform": platform_client})
    set_upstream_client(uc)
    yield uc
    set_upstream_client(None)

def test_live_inprocess(live_inprocess_client, task_client):
    # Seed
    headers = {"X-Verified-Actor-Id": "spiffe://prod.mission.example/map/operator-gateway"}
    resp = task_client.post("/tasks", json={"task_id": "task1", "title": "Test"}, headers=headers)
    assert resp.status_code == 201

    res = get_task("task1")
    assert res["ok"] is True
    assert res["record"]["task_id"] == "task1"
    assert res["record"]["status"] == "PLANNED"
    assert res["record"]["version"] == 1

    pre = preflight_transition("task", "task1", "ASSIGNED")
    assert pre["ok"] is True
    assert pre["valid"] is True

    # Transition
    resp = task_client.post("/tasks/task1/transitions", json={"to_state": "ASSIGNED", "expected_version": 1}, headers=headers)
    assert resp.status_code == 200

    res = get_task("task1")
    assert res["ok"] is True
    assert res["record"]["status"] == "ASSIGNED"
    assert res["record"]["version"] == 2
