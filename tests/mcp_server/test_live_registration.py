import asyncio
from map_mcp.app import build_server

def test_live_registration_off(monkeypatch):
    monkeypatch.setenv("MAP_MCP_LIVE_MODE", "off")
    server = build_server()
    tools = asyncio.run(server.list_tools())  # list[Tool] in mcp 1.30
    assert len(tools) == 15
    names = [t.name for t in tools]
    assert "get_assignment" not in names

def test_live_registration_on(monkeypatch):
    monkeypatch.setenv("MAP_MCP_LIVE_MODE", "loopback")
    monkeypatch.setenv("MAP_MCP_ASSIGNMENT_URL", "http://127.0.0.1")
    monkeypatch.setenv("MAP_MCP_TASK_URL", "http://127.0.0.1")
    monkeypatch.setenv("MAP_MCP_PLATFORM_URL", "http://127.0.0.1")
    server = build_server()
    tools = asyncio.run(server.list_tools())  # list[Tool] in mcp 1.30
    assert len(tools) == 21
    names = [t.name for t in tools]
    assert "get_assignment" in names
