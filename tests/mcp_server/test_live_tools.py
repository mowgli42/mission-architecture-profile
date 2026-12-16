import pytest
import httpx
from map_mcp.live_tools import (
    get_assignment, list_assignments, get_task, get_platform, preflight_transition, set_upstream_client
)
from map_mcp.upstream import UpstreamClient
from map_mcp.live_config import LiveConfig

@pytest.fixture
def fake_upstream():
    cfg = LiveConfig(mode="loopback", assignment_url="http://test", task_url="http://test", platform_url="http://test")
    def handler(request):
        if "bad" in str(request.url):
            return httpx.Response(200, json={"bad": "shape"})
        if request.url.path.startswith("/assignments/"):
            return httpx.Response(200, json={"assignment_id": "a1", "status": "active", "version": 1})
        if "tasks" in str(request.url):
            return httpx.Response(200, json={"task_id": "t1", "status": "PLANNED", "version": 1})
        if "platforms" in str(request.url):
            return httpx.Response(200, json={"platform_id": "p1", "status": "active", "version": 1})
        if request.url.path == "/assignments":
            return httpx.Response(200, json={"assignments": [{"assignment_id": f"a{i}", "status": "active", "version": 1} for i in range(5)]})
        return httpx.Response(404)
    
    client = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://test")
    uc = UpstreamClient(cfg, {"assignment": client, "task": client, "platform": client})
    set_upstream_client(uc)
    yield uc
    set_upstream_client(None)

def test_get_assignment(fake_upstream):
    res = get_assignment("a1")
    assert res["ok"] is True
    assert res["record"]["assignment_id"] == "a1"
    assert "read" in res

def test_get_assignment_mismatch(fake_upstream):
    res = get_assignment("bad")
    assert res["ok"] is False
    assert res["error"]["code"] == "UPSTREAM_BAD_RESPONSE"

def test_list_assignments(fake_upstream):
    res = list_assignments(limit=3)
    assert res["ok"] is True
    assert len(res["records"]) == 3
    assert res["truncated"] is True

def test_get_task(fake_upstream):
    res = get_task("t1")
    assert res["ok"] is True
    assert res["record"]["task_id"] == "t1"

def test_get_platform(fake_upstream):
    res = get_platform("p1")
    assert res["ok"] is True

def test_preflight_transition(fake_upstream):
    res = preflight_transition("task", "t1", "ASSIGNED")
    assert res["ok"] is True
    assert res["valid"] is True
    assert res["current_version"] == 1

def test_preflight_transition_invalid_target(fake_upstream):
    res = preflight_transition("task", "t1", "unknown_state")
    assert res["ok"] is True
    assert res["valid"] is False
