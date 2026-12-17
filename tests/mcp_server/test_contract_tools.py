"""Read-only contract tools reuse map_contracts.lint and never write to the repo."""
import asyncio
import json

import pytest
from mcp.shared.memory import create_connected_server_and_client_session

from map_mcp.app import build_server
from map_mcp.contract_tools import (
    CONTRACTS_DIR,
    check_contract_compatibility,
    get_service_contract,
    lint_contract_draft,
    list_service_contracts,
)

CONSUMER = """---
contract: tasking-service
format: map-contract/1
version: 0.1.0
kind: consumer
messages: []
produces: []
consumes:
  - message: StateTransitioned
    from: [task-service]
    fields:
      - {name: entity.id, type: string, required: true}
      - {name: transition.to, type: string, required: true}
%s
---

### Consumes: StateTransitioned

| Field | Type | Required | Dictionary ref | Notes |
|---|---|---|---|---|
| `entity.id` | string | yes | `entity.id` | |
| `transition.to` | string | yes | `transition.to` | |
%s
"""


def test_list_service_contracts():
    res = list_service_contracts()
    assert res["ok"] and res["lint_findings"] == 0
    by_id = {c["id"]: c for c in res["contracts"]}
    assert set(by_id) == {"assignment-service", "task-service", "platform-service", "debrief-service"}
    assert by_id["task-service"]["produces"] == ["StateTransitioned"]
    assert "POST /tasks" in by_id["task-service"]["endpoints"]
    assert by_id["debrief-service"]["consumes"][0]["message"] == "StateTransitioned"


def test_get_service_contract():
    res = get_service_contract("task-service")
    assert res["front_matter"]["contract"] == "task-service"
    assert "## 1. Purpose" in res["markdown"]
    assert get_service_contract("data-dictionary")["front_matter"]["fields"]["event_id"]["format"] == "uuid"
    assert "Lint rules" in get_service_contract("README")["markdown"]


@pytest.mark.parametrize("bad", ["nope", "../AGENTS", "task-service/../../x", "TASK-SERVICE", ""])
def test_unknown_or_unsafe_ids_rejected(bad):
    res = get_service_contract(bad)
    assert res["ok"] is False and res["error"]["code"] in ("UNKNOWN_CONTRACT", "INVALID_INPUT")


def test_check_compatibility():
    assert check_contract_compatibility() == {"ok": True, "scope": "all", "compatible": True, "findings": []}
    pair = check_contract_compatibility("task-service", "debrief-service")
    assert pair["compatible"] is True and pair["scope"] == "task-service -> debrief-service"
    assert check_contract_compatibility("task-service")["error"]["code"] == "INVALID_INPUT"
    assert check_contract_compatibility("ghost", "debrief-service")["error"]["code"] == "UNKNOWN_CONTRACT"


def test_lint_good_draft_consumer():
    before = sorted(p.name for p in CONTRACTS_DIR.rglob("*"))
    res = lint_contract_draft(CONSUMER % ("", ""))
    assert res == {"ok": True, "contract": "tasking-service", "valid": True, "findings": [], "findings_in_other_contracts": []}
    assert sorted(p.name for p in CONTRACTS_DIR.rglob("*")) == before  # nothing written to the repo


def test_lint_draft_that_needs_a_missing_field():
    draft = CONSUMER % ("      - {name: priority, type: integer, required: true}",
                        "| `priority` | integer | yes | `priority` | |")
    res = lint_contract_draft(draft)
    assert res["valid"] is False
    rules = {f["rule"] for f in res["findings"]}
    assert {"C002", "C006"} <= rules  # no dictionary entry, and task-service doesn't send it
    assert all(f["path"] == "contracts/tasking-service/CONTRACT.md" for f in res["findings"])


def test_lint_draft_replacing_a_producer_flags_its_consumers():
    text = (CONTRACTS_DIR / "task-service/CONTRACT.md").read_text()
    broken = text.replace("  - name: occurred_at\n    type: string\n    required: true\n",
                          "  - name: occurred_at\n    type: string\n    required: false\n", 1)
    res = lint_contract_draft(broken)
    assert any(f["rule"] == "C008" and "occurred_at" in f["message"] for f in res["findings_in_other_contracts"])


def test_lint_draft_rejects_garbage():
    assert lint_contract_draft("no front matter")["error"]["code"] == "CONTRACT_INVALID"
    assert lint_contract_draft("---\ncontract: ../x\n---\n")["error"]["code"] == "CONTRACT_INVALID"


def test_contract_resource_over_mcp():
    async def run():
        async with create_connected_server_and_client_session(build_server()) as client:
            res = await client.read_resource("map://contracts/task-service")
            assert res.contents[0].text.startswith("---\ncontract: task-service")
            bad = await client.read_resource("map://contracts/nope")
            assert json.loads(bad.contents[0].text)["error"]["code"] == "UNKNOWN_CONTRACT"
            out = await client.call_tool("check_contract_compatibility", {})
            assert json.loads(out.content[0].text)["compatible"] is True
    asyncio.run(run())
