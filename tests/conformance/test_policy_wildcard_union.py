"""Regression: a named-operation grant must not override a "*" grant (policy.py union semantics)."""
from pathlib import Path

import pytest

from services.common.policy import ServicePolicy, load_service_policy

GATEWAY = "spiffe://prod.mission.example/map/operator-gateway"
DEBRIEF = "spiffe://prod.mission.example/map/debrief-service"
MCP_READER = "spiffe://prod.mission.example/map/mcp-reader"
UNKNOWN = "spiffe://prod.mission.example/map/unknown-service"

READ_OPS = {
    "assignment-service": ["get_assignment", "list_assignments"],
    "task-service": ["get_task"],
    "platform-service": ["get_platform"],
}
COMMAND_OPS = {
    "assignment-service": ["*", "transition_assignment", "create_assignment"],
    "task-service": ["*", "transition_task", "create_task"],
    "platform-service": ["*", "transition_platform", "create_platform"],
}


@pytest.mark.parametrize("service", sorted(READ_OPS))
def test_operator_gateway_keeps_wildcard_on_named_read_ops(service):
    policy = load_service_policy(service)
    for op in READ_OPS[service]:
        assert policy.is_allowed(op, GATEWAY), f"{service}:{op} must allow operator-gateway via '*'"


def test_operator_gateway_allowed_get_task():
    assert load_service_policy("task-service").is_allowed("get_task", GATEWAY)


@pytest.mark.parametrize("service", sorted(READ_OPS))
def test_debrief_still_limited(service):
    policy = load_service_policy(service)
    for op in COMMAND_OPS[service]:
        assert not policy.is_allowed(op, DEBRIEF), f"debrief must not get {service}:{op}"


def test_debrief_keeps_its_named_reads():
    policy = load_service_policy("task-service")
    assert policy.is_allowed("get_task", DEBRIEF)
    assert policy.is_allowed("list_task_events", DEBRIEF)


@pytest.mark.parametrize("service", sorted(READ_OPS))
def test_mcp_reader_read_only(service):
    policy = load_service_policy(service)
    for op in READ_OPS[service]:
        assert policy.is_allowed(op, MCP_READER)
    for op in COMMAND_OPS[service]:
        assert not policy.is_allowed(op, MCP_READER), f"mcp-reader must not get {service}:{op}"


@pytest.mark.parametrize("service", sorted(READ_OPS))
def test_unknown_id_denied(service):
    policy = load_service_policy(service)
    for op in READ_OPS[service] + COMMAND_OPS[service]:
        assert not policy.is_allowed(op, UNKNOWN)


def test_missing_policy_file_is_deny_all(tmp_path: Path):
    policy = load_service_policy("no-such-service", policies_dir=tmp_path)
    assert policy.operation_allowlists == {}
    assert not policy.is_allowed("*", GATEWAY)
    assert not policy.is_allowed("get_task", GATEWAY)


def test_star_actor_entry_admits_any_actor():
    policy = ServicePolicy(service_name="x", operation_allowlists={"get_x": frozenset({"*"})})
    assert policy.is_allowed("get_x", UNKNOWN)
    assert not policy.is_allowed("delete_x", UNKNOWN)
