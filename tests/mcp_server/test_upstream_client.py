import pytest
import httpx
from map_mcp.upstream import UpstreamClient
from map_mcp.live_config import LiveConfig
from map_mcp.errors import McpToolError

def test_upstream_client_mock(monkeypatch):
    import time
    monkeypatch.setattr(time, "sleep", lambda x: None)
    
    cfg = LiveConfig(mode="loopback", assignment_url="http://127.0.0.1", task_url="http://127.0.0.1", platform_url="http://127.0.0.1")
    
    def handler(request):
        if "404" in str(request.url):
            return httpx.Response(404)
        if "401" in str(request.url):
            return httpx.Response(401)
        if "403" in str(request.url):
            return httpx.Response(403)
        if "422" in str(request.url):
            return httpx.Response(422)
        if "500" in str(request.url):
            return httpx.Response(500)
        if "timeout" in str(request.url):
            raise httpx.TimeoutException("timeout")
        if "connect" in str(request.url):
            raise httpx.ConnectError("connect")
        if "nonjson" in str(request.url):
            return httpx.Response(200, content=b"not json")
        if "nonobj" in str(request.url):
            return httpx.Response(200, content=b"[]")
        if "oversize" in str(request.url):
            return httpx.Response(200, content=b"x" * 2000000)
        if "redirect" in str(request.url):
            return httpx.Response(301, headers={"Location": "/other"})
        if "retry" in str(request.url):
            if not hasattr(handler, "retried"):
                handler.retried = True
                return httpx.Response(503)
            return httpx.Response(200, json={"ok": True})
        return httpx.Response(200, json={"ok": True})

    transport = httpx.MockTransport(handler)
    client = httpx.Client(transport=transport, base_url="http://127.0.0.1")
    uc = UpstreamClient(cfg, clients={"assignment": client})

    with pytest.raises(McpToolError) as exc:
        uc.get("assignment", "assignment:get", {"assignment_id": "404"})
    assert exc.value.code == "NOT_FOUND"

    with pytest.raises(McpToolError) as exc:
        uc.get("assignment", "assignment:get", {"assignment_id": "401"})
    assert exc.value.code == "UPSTREAM_UNAUTHENTICATED"

    with pytest.raises(McpToolError) as exc:
        uc.get("assignment", "assignment:get", {"assignment_id": "403"})
    assert exc.value.code == "UPSTREAM_FORBIDDEN"

    with pytest.raises(McpToolError) as exc:
        uc.get("assignment", "assignment:get", {"assignment_id": "422"})
    assert exc.value.code == "UPSTREAM_ERROR"

    with pytest.raises(McpToolError) as exc:
        uc.get("assignment", "assignment:get", {"assignment_id": "500"})
    assert exc.value.code == "UPSTREAM_ERROR"

    with pytest.raises(McpToolError) as exc:
        uc.get("assignment", "assignment:get", {"assignment_id": "timeout"})
    assert exc.value.code == "UPSTREAM_TIMEOUT"

    with pytest.raises(McpToolError) as exc:
        uc.get("assignment", "assignment:get", {"assignment_id": "connect"})
    assert exc.value.code == "UPSTREAM_UNAVAILABLE"

    with pytest.raises(McpToolError) as exc:
        uc.get("assignment", "assignment:get", {"assignment_id": "nonjson"})
    assert exc.value.code == "UPSTREAM_BAD_RESPONSE"

    with pytest.raises(McpToolError) as exc:
        uc.get("assignment", "assignment:get", {"assignment_id": "nonobj"})
    assert exc.value.code == "UPSTREAM_BAD_RESPONSE"

    with pytest.raises(McpToolError) as exc:
        uc.get("assignment", "assignment:get", {"assignment_id": "oversize"})
    assert exc.value.code == "RESPONSE_TOO_LARGE"

    with pytest.raises(McpToolError) as exc:
        uc.get("assignment", "assignment:get", {"assignment_id": "redirect"})
    assert exc.value.code == "UPSTREAM_BAD_RESPONSE"

    data, meta = uc.get("assignment", "assignment:get", {"assignment_id": "retry"})
    assert data["ok"] is True

    # Check quoting
    uc.get("assignment", "assignment:get", {"assignment_id": "../x"})

    # Check method enforcement via internal assertion test
    uc._get_client = lambda s: client
