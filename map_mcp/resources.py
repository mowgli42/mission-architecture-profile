import json
import logging
import re
from functools import wraps

from map_mcp.errors import McpToolError, error_response
from map_mcp.registry import (
    DOCS,
    SCHEMAS,
    initial_state,
    normalize_service,
    read_allowed,
    states,
    terminal_states,
    transitions,
)


def _safe_resource(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except McpToolError as e:
            return json.dumps(error_response(e.code, e.message, e.details))
        except Exception:
            logging.getLogger(__name__).exception("Unexpected error in resource %s", func.__name__)
            return json.dumps(error_response("INTERNAL_ERROR", "Unexpected server error"))
    return wrapper

@_safe_resource
def read_doc(name: str) -> str:
    if name not in DOCS:
        raise McpToolError("UNKNOWN_RESOURCE", f"Unknown doc {name}")
    return read_allowed(DOCS[name])

@_safe_resource
def read_skill() -> str:
    return read_allowed("skills/map-skill.md")

@_safe_resource
def read_schema(name: str) -> str:
    if name not in SCHEMAS:
        raise McpToolError("UNKNOWN_RESOURCE", f"Unknown schema {name}")
    return read_allowed(SCHEMAS[name])

@_safe_resource
def read_service_md(service: str) -> str:
    k = normalize_service(service)
    return read_allowed(f"services/{k}-service/SERVICE.md")

@_safe_resource
def read_state_model(service: str) -> str:
    k = normalize_service(service)
    t = transitions(k)
    res = {
        "ok": True,
        "service": k,
        "initial_state": initial_state(k),
        "states": states(k),
        "terminal_states": terminal_states(k),
        "transitions": {s: list(tgts) for s, tgts in t.items()}
    }
    return json.dumps(res)

@_safe_resource
def read_openspec(capability: str) -> str:
    if not re.match(r"^[a-z0-9][a-z0-9-]*$", capability):
        raise McpToolError("UNKNOWN_RESOURCE", "Invalid openspec capability name")
    from map_mcp.registry import openspec_capabilities
    if capability not in openspec_capabilities():
        raise McpToolError("UNKNOWN_RESOURCE", f"Unknown openspec capability {capability}")
    return read_allowed(f"openspec/specs/{capability}/spec.md")


@_safe_resource
def read_contract(name: str) -> str:
    from map_mcp.contract_tools import contract_path
    return contract_path(name).read_text()
