"""Services echo a well-formed X-Correlation-ID (settlement P4 / D2) and never change the body."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, *sorted((ROOT / "services").glob("*-service/src"))):
    if str(p) not in sys.path:
        sys.path.append(str(p))

import pytest
from fastapi.testclient import TestClient

from services.common.outbox_dispatcher import JsonlFileSink

GATEWAY = {"X-Verified-Actor-Id": "spiffe://prod.mission.example/map/operator-gateway"}


@pytest.fixture(params=["task", "assignment", "platform"])
def client(request, tmp_path):
    mod = __import__(f"{request.param}_service.main", fromlist=["create_app"])
    with TestClient(mod.create_app(db_path=tmp_path / "s.db", sink=JsonlFileSink(tmp_path / "s.jsonl"))) as c:
        yield c


def test_valid_id_echoed_on_get_and_body_unchanged(client):
    plain = client.get("/health/outbox").json()
    resp = client.get("/health/outbox", headers={"X-Correlation-ID": "valid-123:a.b"})
    assert resp.headers["X-Correlation-ID"] == "valid-123:a.b"
    assert resp.json() == plain


def test_valid_id_echoed_on_post(tmp_path):
    from task_service.main import create_app

    with TestClient(create_app(db_path=tmp_path / "t.db", sink=JsonlFileSink(tmp_path / "t.jsonl"))) as c:
        resp = c.post("/tasks", json={"task_id": "t1", "title": "x"}, headers={**GATEWAY, "X-Correlation-ID": "c-post"})
    assert resp.status_code == 201
    assert resp.headers["X-Correlation-ID"] == "c-post"


@pytest.mark.parametrize("value", ["invalid@#!", "x" * 129, "has space"])
def test_malformed_id_not_echoed(client, value):
    assert "X-Correlation-ID" not in client.get("/health/outbox", headers={"X-Correlation-ID": value}).headers


def test_missing_id_not_generated(client):
    assert "X-Correlation-ID" not in client.get("/health/outbox").headers
