"""Phase B safety properties: GET-only, no identity headers, correlation id (D2), quoting, no TRANSITIONS copy."""
import asyncio
import inspect
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from map_mcp import live_tools
from map_mcp.app import build_server
from map_mcp.live_config import LiveConfig
from map_mcp.upstream import UpstreamClient
from services.common.outbox_dispatcher import JsonlFileSink

ROOT = Path(__file__).resolve().parents[2]
GATEWAY = {"X-Verified-Actor-Id": "spiffe://prod.mission.example/map/operator-gateway"}
CFG = LiveConfig(mode="loopback", assignment_url="http://127.0.0.1", task_url="http://127.0.0.1", platform_url="http://127.0.0.1")


@pytest.fixture
def recorder():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        path = request.url.path
        if path == "/assignments":
            return httpx.Response(200, json={"assignments": []})
        if path.startswith("/redirect"):
            return httpx.Response(302, headers={"Location": "http://elsewhere/"})
        kind, _, raw_id = path.strip("/").partition("/")
        key = {"assignments": "assignment_id", "tasks": "task_id", "platforms": "platform_id"}[kind]
        return httpx.Response(200, json={key: _unquote(raw_id), "status": "PLANNED", "version": 1})

    client = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://127.0.0.1", follow_redirects=False)
    live_tools.set_upstream_client(UpstreamClient(CFG, {"assignment": client, "task": client, "platform": client}))
    yield seen
    live_tools.set_upstream_client(None)


def _unquote(v: str) -> str:
    from urllib.parse import unquote
    return unquote(v)


def _call_every_tool():
    return [
        live_tools.get_assignment("a1"),
        live_tools.list_assignments(asset_id="asset-1"),
        live_tools.get_task("t1"),
        live_tools.get_platform("p1"),
        live_tools.preflight_transition("task", "t1", "ASSIGNED"),
        live_tools.get_live_config(),
    ]


def test_every_tool_sends_only_get_without_identity_headers(recorder):
    results = _call_every_tool()
    assert all(r["ok"] for r in results), results
    assert len(recorder) == 5  # get_live_config makes no network call
    for req in recorder:
        assert req.method == "GET"
        names = {h.lower() for h in req.headers}
        assert "authorization" not in names
        assert not any(n.startswith("x-verified-actor") for n in names)
        assert req.headers["accept"] == "application/json"
        assert req.headers["user-agent"] == "map-mcp/phase-b"


def test_correlation_id_generated_per_call_and_reported(recorder):
    a = live_tools.get_task("t1")
    b = live_tools.get_task("t1")
    sent = [r.headers["x-correlation-id"] for r in recorder]
    assert sent == [a["read"]["correlation_id"], b["read"]["correlation_id"]]
    assert sent[0] != sent[1]
    assert a["read"]["correlation_echoed"] is False  # mock does not echo


def test_caller_correlation_id_is_sent_as_is(recorder):
    res = live_tools.get_platform("p1", correlation_id="run-42:step.1")
    assert recorder[-1].headers["x-correlation-id"] == "run-42:step.1"
    assert res["read"]["correlation_id"] == "run-42:step.1"


@pytest.mark.parametrize("bad", ["", "has space", "x" * 129, "a/b", "semi;colon"])
def test_invalid_correlation_id_rejected_before_any_request(recorder, bad):
    res = live_tools.get_task("t1", correlation_id=bad)
    assert res["ok"] is False and res["error"]["code"] == "INVALID_INPUT"
    assert recorder == []


@pytest.mark.parametrize("bad_id", ["a/b", "../x/y", "", "x" * 129, "line\nbreak"])
def test_ids_that_could_change_the_path_are_rejected(recorder, bad_id):
    res = live_tools.get_task(bad_id)
    assert res["ok"] is False and res["error"]["code"] == "INVALID_INPUT"
    assert recorder == []


def test_path_args_are_quoted():
    seen = []
    client = httpx.Client(transport=httpx.MockTransport(lambda r: (seen.append(r), httpx.Response(404))[1]), base_url="http://127.0.0.1")
    with pytest.raises(Exception):
        UpstreamClient(CFG, {"task": client}).get("task", "task:get", {"task_id": "../x"})
    assert seen[0].url.raw_path == b"/tasks/..%2Fx"


def test_redirect_is_not_followed(recorder):
    client = UpstreamClient(CFG)._get_client("task")
    assert client.follow_redirects is False and client.trust_env is False


def test_no_actor_parameter_and_no_transitions_copy(monkeypatch):
    for fn in (live_tools.get_assignment, live_tools.list_assignments, live_tools.get_task,
               live_tools.get_platform, live_tools.preflight_transition, live_tools.get_live_config):
        assert "actor" not in inspect.signature(fn).parameters
    for f in (ROOT / "map_mcp").glob("*.py"):
        text = f.read_text()
        assert "X-Verified-Actor" not in text, f
        assert "TRANSITIONS =" not in text and "TRANSITIONS: " not in text, f
        assert ".post(" not in text and '"POST"' not in text, f


def test_default_mode_exposes_only_phase_a_tools(monkeypatch):
    monkeypatch.delenv("MAP_MCP_LIVE_MODE", raising=False)
    names = {t.name for t in asyncio.run(build_server().list_tools())}
    assert len(names) == 15 and "get_task" not in names


def test_real_service_echoes_correlation_id(tmp_path):
    from task_service.main import create_app

    with TestClient(create_app(db_path=tmp_path / "t.db", sink=JsonlFileSink(tmp_path / "t.jsonl"))) as svc:
        assert svc.post("/tasks", json={"task_id": "t9", "title": "x"}, headers=GATEWAY).status_code == 201
        live_tools.set_upstream_client(UpstreamClient(CFG, {"task": svc}))
        try:
            res = live_tools.get_task("t9", correlation_id="corr-9")
        finally:
            live_tools.set_upstream_client(None)
    assert res["ok"] is True
    assert res["read"]["correlation_id"] == "corr-9"
    assert res["read"]["correlation_echoed"] is True
    assert res["record"]["status"] == "PLANNED"
