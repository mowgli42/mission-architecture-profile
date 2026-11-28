from datetime import datetime
from typing import Iterable

def _time(event: dict) -> datetime:
    return datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00"))

def reconstruct_entity(events: Iterable[dict], entity_id: str, at: str | None = None) -> dict:
    """Purely reconstruct state from ordered operational events."""
    cutoff=datetime.fromisoformat(at.replace("Z", "+00:00")) if at else None
    selected=[e for e in events if e.get("entity_id")==entity_id and (cutoff is None or _time(e)<=cutoff)]
    state=selected[-1]["new_state"] if selected else None
    return {"entity_id":entity_id,"state":state,"as_of":at,"event_count":len(selected)}

def timeline(events: Iterable[dict], entity_id: str) -> list[dict]:
    """Return recorded transitions without adding inferred causes."""
    return [{"timestamp":e["timestamp"],"previous_state":e["previous_state"],"new_state":e["new_state"],"actor":e["actor"],"reason_code":e["reason_code"],"reason_text":e.get("reason_text"),"event_id":e["event_id"],"correlation_id":e["correlation_id"],"causation_id":e.get("causation_id")} for e in events if e.get("entity_id")==entity_id]

def debrief(events: Iterable[dict], entity_id: str) -> dict:
    ordered=list(events)
    return {"recorded_facts":{"entity_id":entity_id,"timeline":timeline(ordered,entity_id),"final_state":reconstruct_entity(ordered,entity_id)["state"]},"analytical_commentary":[],"limitations":["No causal conclusion is inferred from event ordering alone.","Application logs and telemetry are not included in this reconstruction."]}
