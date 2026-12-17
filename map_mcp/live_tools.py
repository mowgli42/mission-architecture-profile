import re
import uuid
from typing import Any

from map_mcp.errors import McpToolError, safe_tool
from map_mcp.limits import LIST_DEFAULT_LIMIT, LIST_MAX_LIMIT, MAX_ID_LEN, MAX_RESPONSE_BYTES
from map_mcp.live_config import load_live_config
from map_mcp.registry import normalize_service
from map_mcp.tools import validate_transition as phase_a_validate_transition
from map_mcp.upstream import UpstreamClient

ID_REGEX = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")

def check_id(val: str | None, name: str) -> str | None:
    if val is None:
        return None
    if not isinstance(val, str) or not ID_REGEX.match(val):
        raise McpToolError("INVALID_INPUT", f"Invalid {name}")
    return val

def check_correlation_id(corr_id: str | None) -> str:
    if corr_id is None:
        return str(uuid.uuid4())
    return check_id(corr_id, "correlation_id")

_client: UpstreamClient | None = None


def set_upstream_client(client: UpstreamClient | None) -> None:
    """Test hook: inject a client (e.g. one built over TestClient/MockTransport)."""
    global _client
    _client = client


def _get_client() -> UpstreamClient:
    global _client
    if _client is None:
        _client = UpstreamClient(load_live_config())
    return _client

def _validate_record(record: dict, id_field: str, expected_id: str):
    if record.get(id_field) != expected_id or not isinstance(record.get("status"), str) or not isinstance(record.get("version"), int):
        raise McpToolError("UPSTREAM_BAD_RESPONSE", "Invalid record shape")

@safe_tool
def get_assignment(assignment_id: str, correlation_id: str | None = None) -> dict:
    check_id(assignment_id, "assignment_id")
    corr_id = check_correlation_id(correlation_id)
    client = _get_client()
    record, meta = client.get("assignment", "assignment:get", {"assignment_id": assignment_id}, correlation_id=corr_id)
    _validate_record(record, "assignment_id", assignment_id)
    return {"ok": True, "service": "assignment", "entity_type": "Assignment", "record": record, "read": meta}

@safe_tool
def list_assignments(asset_id: str | None = None, limit: int = LIST_DEFAULT_LIMIT, correlation_id: str | None = None) -> dict:
    check_id(asset_id, "asset_id")
    corr_id = check_correlation_id(correlation_id)
    if not isinstance(limit, int) or limit < 1 or limit > LIST_MAX_LIMIT:
        raise McpToolError("INVALID_INPUT", "Invalid limit")
    
    client = _get_client()
    params = {"asset_id": asset_id} if asset_id else None
    data, meta = client.get("assignment", "assignment:list", {}, params=params, correlation_id=corr_id)
    
    if "assignments" not in data or not isinstance(data["assignments"], list):
        raise McpToolError("UPSTREAM_BAD_RESPONSE", "Invalid list response")
        
    records = data["assignments"]
    for r in records:
        if not isinstance(r.get("status"), str) or not isinstance(r.get("version"), int):
            raise McpToolError("UPSTREAM_BAD_RESPONSE", "Invalid list item shape")
            
    truncated = len(records) > limit
    results = records[:limit]
    
    return {"ok": True, "service": "assignment", "records": results, "count": len(results), "limit": limit, "truncated": truncated, "read": meta}

@safe_tool
def get_task(task_id: str, correlation_id: str | None = None) -> dict:
    check_id(task_id, "task_id")
    corr_id = check_correlation_id(correlation_id)
    client = _get_client()
    record, meta = client.get("task", "task:get", {"task_id": task_id}, correlation_id=corr_id)
    _validate_record(record, "task_id", task_id)
    return {"ok": True, "service": "task", "entity_type": "Task", "record": record, "read": meta}

@safe_tool
def get_platform(platform_id: str, correlation_id: str | None = None) -> dict:
    check_id(platform_id, "platform_id")
    corr_id = check_correlation_id(correlation_id)
    client = _get_client()
    record, meta = client.get("platform", "platform:get", {"platform_id": platform_id}, correlation_id=corr_id)
    _validate_record(record, "platform_id", platform_id)
    return {"ok": True, "service": "platform", "entity_type": "Platform", "record": record, "read": meta}

@safe_tool
def preflight_transition(service_name: str, entity_id: str, target_state: str, correlation_id: str | None = None) -> dict:
    k = normalize_service(service_name)
    check_id(entity_id, "entity_id")
    corr_id = check_correlation_id(correlation_id)
    
    client = _get_client()
    record, meta = client.get(k, f"{k}:get", {f"{k}_id": entity_id}, correlation_id=corr_id)
    
    _validate_record(record, f"{k}_id", entity_id)
    current_state = record.get("status")
    current_version = record.get("version")
    
    if not isinstance(current_state, str) or not isinstance(current_version, int):
         raise McpToolError("UPSTREAM_BAD_RESPONSE", "Invalid record shape")
         
    res = phase_a_validate_transition(k, current_state, target_state)
    if not res.get("ok"):
        return res
        
    res["advisory"] = True
    res["entity_id"] = entity_id
    res["current_version"] = current_version
    res["read"] = meta
    res["note"] = "Advisory only; the owning service decides."
    
    return res

@safe_tool
def get_live_config() -> dict:
    cfg = load_live_config()
    from urllib.parse import urlparse
    
    services = {}
    for svc in ("assignment", "task", "platform"):
        url = getattr(cfg, f"{svc}_url")
        services[svc] = {"configured": bool(url), "host": urlparse(url).hostname if url else None}
        
    return {
        "ok": True,
        "mode": cfg.mode,
        "services": services,
        "limits": {
            "max_response_bytes": MAX_RESPONSE_BYTES,
            "list_default_limit": LIST_DEFAULT_LIMIT,
            "list_max_limit": LIST_MAX_LIMIT,
            "max_id_len": MAX_ID_LEN
        }
    }
