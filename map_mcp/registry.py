from collections.abc import Mapping

from map_mcp.bootstrap import ROOT
from map_mcp.errors import McpToolError
from map_mcp.limits import MAX_FILE_BYTES

SCHEMAS = {
    "event-envelope": "schemas/common/event-envelope.schema.json",
    "actor-context": "schemas/common/actor-context.schema.json",
    "state-transition-event": "schemas/events/state-transition-event.schema.json",
    "state-transition": "schemas/events/state-transition-event.schema.json",
    "mission-event": "schemas/events/mission-event.schema.json",
    "service-contract": "schemas/contracts/service-contract.schema.json",
}

DOCS = {
    "mma-001": "docs/MMA-001-principles.md",
    "mma-002": "docs/MMA-002-mission-thread-architecture.md",
    "component-taxonomy": "docs/component-taxonomy.md",
    "service-responsibilities": "docs/service-responsibilities.md",
    "spiffe-identity": "docs/spiffe-identity.md",
    "standards-routing": "docs/standards-routing.md",
    "uci-message-map": "docs/uci-message-map.md",
}

SERVICES = ("assignment", "task", "platform")

def openspec_capabilities() -> list[str]:
    base = ROOT / "openspec/specs"
    return sorted(d.name for d in base.iterdir() if d.is_dir() and (d / "spec.md").is_file())

def normalize_service(name: str) -> str:
    if not isinstance(name, str):
        raise McpToolError("INVALID_INPUT", "service_name must be a string")
    n = name.strip().lower()
    n = n.removesuffix("-service")
    if n not in ("assignment", "task", "platform"):
        raise McpToolError("UNKNOWN_SERVICE", f"Unknown service: {name}", {"allowed": ["assignment", "task", "platform"]})
    return n

def get_service_module(key: str):
    if key == "assignment":
        import assignment_service.domain.state_machine as sm
    elif key == "task":
        import task_service.domain.state_machine as sm
    elif key == "platform":
        import platform_service.domain.state_machine as sm
    else:
        raise McpToolError("UNKNOWN_SERVICE", f"Unknown service: {key}")
    return sm

def transitions(key: str) -> Mapping[str, tuple[str, ...]]:
    return get_service_module(key).TRANSITIONS

def initial_state(key: str) -> str:
    return get_service_module(key).INITIAL_STATE

def states(key: str) -> list[str]:
    return list(transitions(key).keys())

def terminal_states(key: str) -> list[str]:
    return [s for s, tgts in transitions(key).items() if not tgts]

def read_allowed(rel_path: str) -> str:
    p = ROOT / rel_path
    if not p.exists() or not p.is_file():
        raise McpToolError("CONTRACT_FILE_MISSING", f"File missing: {rel_path}")
    if p.stat().st_size > MAX_FILE_BYTES:
        raise McpToolError("PAYLOAD_TOO_LARGE", f"File too large: {rel_path}")
    return p.read_text(encoding="utf-8")
