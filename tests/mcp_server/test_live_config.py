import os
from map_mcp.live_config import load_live_config

def test_live_config_defaults(monkeypatch):
    monkeypatch.delenv("MAP_MCP_LIVE_MODE", raising=False)
    cfg = load_live_config()
    assert cfg.mode == "off"
    assert cfg.assignment_url is None

def test_live_config_invalid_mode(monkeypatch):
    monkeypatch.setenv("MAP_MCP_LIVE_MODE", "invalid")
    cfg = load_live_config()
    assert cfg.mode == "off"

def test_live_config_loopback(monkeypatch):
    monkeypatch.setenv("MAP_MCP_LIVE_MODE", "loopback")
    monkeypatch.setenv("MAP_MCP_ASSIGNMENT_URL", "http://127.0.0.1:8000")
    monkeypatch.setenv("MAP_MCP_TASK_URL", "http://example.com")
    cfg = load_live_config()
    assert cfg.mode == "loopback"
    assert cfg.assignment_url == "http://127.0.0.1:8000"
    assert cfg.task_url is None

def test_live_config_gateway_https(monkeypatch):
    monkeypatch.setenv("MAP_MCP_LIVE_MODE", "gateway")
    monkeypatch.setenv("MAP_MCP_ASSIGNMENT_URL", "http://example.com")
    monkeypatch.setenv("MAP_MCP_TASK_URL", "https://example.com")
    cfg = load_live_config()
    assert cfg.mode == "gateway"
    assert cfg.assignment_url is None
    assert cfg.task_url == "https://example.com"

def test_live_config_userinfo(monkeypatch):
    monkeypatch.setenv("MAP_MCP_LIVE_MODE", "gateway")
    monkeypatch.setenv("MAP_MCP_ASSIGNMENT_URL", "https://user:pass@example.com")
    cfg = load_live_config()
    assert cfg.assignment_url is None

def test_live_config_repr():
    cfg = load_live_config()
    r = repr(cfg)
    assert "tls_cert" not in r
    assert "tls_key" not in r
