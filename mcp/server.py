from pathlib import Path
import json
from mcp.server.fastmcp import FastMCP
from assignment_service.domain.state_machine import TRANSITIONS as ASSIGNMENT_TRANSITIONS
from task_service.domain.state_machine import TRANSITIONS as TASK_TRANSITIONS

ROOT=Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT / "services/assignment-service/src"))
sys.path.insert(0, str(ROOT / "services/task-service/src"))
mcp=FastMCP("Mission Architecture Profile")

@mcp.tool()
def get_rules() -> str:
    """Return the normative MAP architecture rules."""
    return (ROOT/"docs/MMA-001-principles.md").read_text()

@mcp.tool()
def get_service_template(service_name: str) -> str:
    """Return the reference service anatomy and service instructions."""
    if service_name not in {"assignment", "task"}: return "Unknown service; choose assignment or task."
    return (ROOT/f"services/{service_name}-service/SERVICE.md").read_text()

@mcp.tool()
def get_state_model(service_name: str) -> dict:
    """Return a service's explicit states and valid transitions."""
    models={"assignment":dict(ASSIGNMENT_TRANSITIONS),"task":dict(TASK_TRANSITIONS)}
    if service_name not in models: return {"error":"Unknown service"}
    return {"service":service_name,"transitions":models[service_name]}

@mcp.tool()
def get_event_schema() -> dict:
    """Return the normative state-transition event JSON Schema."""
    return json.loads((ROOT/"schemas/events/state-transition-event.schema.json").read_text())

@mcp.tool()
def validate_transition(service_name: str, current_state: str, target_state: str) -> dict:
    """Check whether a transition is allowed; does not change mission data."""
    models={"assignment":ASSIGNMENT_TRANSITIONS,"task":TASK_TRANSITIONS}
    if service_name not in models: return {"valid":False,"reason":"Unknown service"}
    valid=target_state in models[service_name].get(current_state,())
    return {"valid":valid,"service":service_name,"current_state":current_state,"target_state":target_state}

@mcp.tool()
def reconstruct_entity(entity_id: str, events_json: str) -> dict:
    """Reconstruct state from caller-supplied event JSON; no database access."""
    from debrief.reconstruct import reconstruct_from_events

    report = reconstruct_from_events(json.loads(events_json))
    entity = next(
        (e for e in report.reconstructed_entities.values() if e.entity_id == entity_id),
        None,
    )
    return {
        "entity_id": entity_id,
        "entity": None if entity is None else entity.__dict__,
        "evidence": report.evidence.__dict__,
        "causal_links": report.causal_links,
        "external_causation_refs": report.external_causation_refs,
    }

if __name__ == "__main__": mcp.run()
