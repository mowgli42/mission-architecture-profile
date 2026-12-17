import dataclasses
import json
from datetime import datetime
from functools import cache
from typing import Any

from map_mcp import registry
from map_mcp.errors import McpToolError, safe_tool
from map_mcp.limits import MAX_EVENTS, MAX_JSON_BYTES, check_name, check_string_size
from map_mcp.registry import (
    SCHEMAS,
    initial_state,
    normalize_service,
    read_allowed,
    states,
    terminal_states,
    transitions,
)


def _parse_json(s: str, limit: int, name: str) -> Any:
    check_string_size(s, limit, name)
    try:
        data = json.loads(s)
        return data
    except json.JSONDecodeError as e:
        raise McpToolError("MALFORMED_JSON", f"Malformed JSON: {e.msg} at line {e.lineno} col {e.colno}")

@safe_tool
def list_services() -> dict:
    svc_list = []
    for k, kind in [("assignment", "domain_service"), ("task", "domain_service"), ("platform", "platform_domain_service")]:
        svc_list.append({
            "name": k,
            "kind": kind,
            "service_md": f"services/{k}-service/SERVICE.md",
            "initial_state": initial_state(k),
            "states": states(k)
        })
    return {"ok": True, "services": svc_list}

@safe_tool
def get_rules() -> dict:
    return {"ok": True, "path": "docs/MMA-001-principles.md", "content": read_allowed("docs/MMA-001-principles.md")}

@safe_tool
def get_service_template(service_name: str) -> dict:
    k = normalize_service(check_name(service_name, "service_name"))
    path = f"services/{k}-service/SERVICE.md"
    return {"ok": True, "service": k, "path": path, "content": read_allowed(path)}

@safe_tool
def get_state_model(service_name: str) -> dict:
    k = normalize_service(check_name(service_name, "service_name"))
    t = transitions(k)
    return {
        "ok": True,
        "service": k,
        "initial_state": initial_state(k),
        "states": states(k),
        "terminal_states": terminal_states(k),
        "transitions": {s: list(tgts) for s, tgts in t.items()}
    }

@safe_tool
def get_event_schema(schema_name: str = "state-transition") -> dict:
    check_name(schema_name, "schema_name")
    if schema_name not in SCHEMAS:
        raise McpToolError("UNKNOWN_SCHEMA", "Unknown schema", {"allowed": list(SCHEMAS.keys())})
    path = SCHEMAS[schema_name]
    return {"ok": True, "schema_name": schema_name, "path": path, "schema": json.loads(read_allowed(path))}

@safe_tool
def list_contracts() -> dict:
    from map_mcp.registry import DOCS, SERVICES, openspec_capabilities
    resources = [{"uri": f"map://docs/{n}", "description": f"MAP doc {n}", "path": p} for n, p in DOCS.items()]
    resources.append({"uri": "map://skill/map-skill", "description": "MAP AI skill", "path": "skills/map-skill.md"})
    resources += [{"uri": f"map://schemas/{n}", "description": f"JSON Schema {n}", "path": p}
                  for n, p in SCHEMAS.items() if n != "state-transition"]
    for k in SERVICES:
        resources.append({"uri": f"map://services/{k}/service-md", "description": f"{k} SERVICE.md", "path": f"services/{k}-service/SERVICE.md"})
        resources.append({"uri": f"map://services/{k}/state-model", "description": f"{k} state model (from TRANSITIONS)", "path": None})
    resources += [{"uri": f"map://openspec/{c}", "description": f"OpenSpec {c}", "path": f"openspec/specs/{c}/spec.md"}
                  for c in openspec_capabilities()]
    from map_mcp.contract_tools import contract_ids
    resources += [{"uri": f"map://contracts/{n}", "description": f"Service contract {n}", "path": f"contracts/{n}/CONTRACT.md"} for n in contract_ids()]
    resources += [{"uri": "map://contracts/data-dictionary", "description": "Contract data dictionary", "path": "contracts/data-dictionary.md"},
                  {"uri": "map://contracts/README", "description": "Contract format spec", "path": "contracts/README.md"}]
    return {"ok": True, "resources": resources}

@safe_tool
def validate_transition(service_name: str, current_state: str, target_state: str) -> dict:
    k = normalize_service(check_name(service_name, "service_name"))
    check_name(current_state, "current_state")
    check_name(target_state, "target_state")
    st = states(k)
    if current_state not in st:
        return {"ok": True, "valid": False, "service": k, "current_state": current_state, "target_state": target_state, "reason_code": "UNKNOWN_CURRENT_STATE", "reason": None, "allowed_targets": []}
    if target_state not in st:
        return {"ok": True, "valid": False, "service": k, "current_state": current_state, "target_state": target_state, "reason_code": "UNKNOWN_TARGET_STATE", "reason": None, "allowed_targets": list(transitions(k).get(current_state, []))}
    
    from services.common.state_machine import (
        InvalidTransitionError,
        assert_allowed_transition,
    )
    try:
        assert_allowed_transition(transitions(k), current_state=current_state, target_state=target_state)
        return {"ok": True, "valid": True, "service": k, "current_state": current_state, "target_state": target_state, "reason_code": None, "reason": None, "allowed_targets": list(transitions(k)[current_state])}
    except InvalidTransitionError as e:
        return {"ok": True, "valid": False, "service": k, "current_state": current_state, "target_state": target_state, "reason_code": "NOT_ALLOWED", "reason": str(e), "allowed_targets": list(transitions(k)[current_state])}

@cache
def _validator(schema_path: str):
    from map_mcp.bootstrap import ROOT
    from services.common.schema_validation import build_event_schema_validator
    return build_event_schema_validator(ROOT / schema_path)

def _validate_schema(data: dict, schema_path: str, name: str) -> dict:
    # Validator build failures are server faults: let safe_tool map them to INTERNAL_ERROR.
    from services.common.schema_validation import EventSchemaValidationError
    validator = _validator(schema_path)
    try:
        validator(data)
        return {"ok": True, "valid": True, "schema": name, "error_detail": None, "format_checked": False}
    except EventSchemaValidationError as e:
        return {"ok": True, "valid": False, "schema": name, "error_detail": str(e), "format_checked": False}

@safe_tool
def validate_envelope(event_json: str) -> dict:
    data = _parse_json(event_json, MAX_JSON_BYTES, "event_json")
    if not isinstance(data, dict):
        raise McpToolError("INVALID_INPUT", "Top level must be an object")
    return _validate_schema(data, SCHEMAS["event-envelope"], "event-envelope")

@safe_tool
def validate_actor(actor_json: str) -> dict:
    data = _parse_json(actor_json, MAX_JSON_BYTES, "actor_json")
    if not isinstance(data, dict):
        raise McpToolError("INVALID_INPUT", "Top level must be an object")
    return _validate_schema(data, SCHEMAS["actor-context"], "actor-context")

CREATION_FROM = "NONE"

@safe_tool
def validate_state_transition_event(event_json: str, service_name: str | None = None) -> dict:
    k = normalize_service(check_name(service_name, "service_name")) if service_name is not None else None
    data = _parse_json(event_json, MAX_JSON_BYTES, "event_json")
    if not isinstance(data, dict):
        raise McpToolError("INVALID_INPUT", "Top level must be an object")

    res = _validate_schema(data, SCHEMAS["state-transition-event"], "state-transition-event")
    schema_valid = res["valid"]
    
    out = {
        "ok": True,
        "valid": schema_valid,
        "schema": "state-transition-event",
        "schema_valid": schema_valid,
        "transition_valid": None,
        "error_detail": res["error_detail"],
        "transition_detail": None,
        "format_checked": False
    }

    if k is not None and schema_valid:
        # Schema guarantees transition.from / transition.to are present strings.
        frm, to = data["transition"]["from"], data["transition"]["to"]
        if frm == CREATION_FROM:
            # Creation event: services emit from="NONE" on create: valid only into the service's initial state.
            init = registry.initial_state(k)
            ok_init = to == init
            out["transition_valid"] = ok_init
            out["transition_detail"] = {"valid": ok_init, "service": k, "current_state": CREATION_FROM, "target_state": to,
                                        "reason_code": None if ok_init else "NOT_INITIAL_STATE",
                                        "reason": None if ok_init else f"creation must enter initial state {init!r}",
                                        "allowed_targets": [init]}
            out["valid"] = bool(schema_valid and ok_init)
            return out
        tres = validate_transition(k, frm, to)
        if not tres.get("ok"):
            return tres
        out["transition_valid"] = tres["valid"]
        out["transition_detail"] = {key: v for key, v in tres.items() if key != "ok"}
        out["valid"] = bool(schema_valid and tres["valid"])
    return out

@safe_tool
def reconstruct_entity(entity_id: str, events_json: str, as_of: str | None = None, entity_type: str | None = None) -> dict:
    check_name(entity_id, "entity_id")
    if entity_type is not None:
        check_name(entity_type, "entity_type")
    if as_of is not None:
        check_name(as_of, "as_of")
    data = _parse_json(events_json, MAX_JSON_BYTES, "events_json")
    if not isinstance(data, list) or not all(isinstance(e, dict) for e in data):
        raise McpToolError("INVALID_INPUT", "events_json must be a JSON list of objects")
    if len(data) > MAX_EVENTS:
        raise McpToolError("PAYLOAD_TOO_LARGE", f"Too many events: {len(data)}")
    
    if as_of is not None:
        try:
            datetime.fromisoformat(as_of.replace("Z", "+00:00"))
        except ValueError:
            raise McpToolError("INVALID_INPUT", "Invalid as_of date format")

    from debrief.reconstruct import reconstruct_from_events
    report = reconstruct_from_events(data, as_of=as_of)
    
    matches = []
    for e in report.reconstructed_entities.values():
        if e.entity_id == entity_id:
            if entity_type is None or e.entity_type == entity_type:
                matches.append(e)
                
    ambig = False
    entity_dict = None
    if matches:
        entity_dict = dataclasses.asdict(matches[0])
        if len(matches) > 1 and entity_type is None:
            ambig = True

    res = {
        "ok": True,
        "entity_id": entity_id,
        "entity": entity_dict,
        "evidence": dataclasses.asdict(report.evidence),
        "causal_links": [list(t) for t in report.causal_links],
        "external_causation_refs": [list(t) for t in report.external_causation_refs],
        "recorded_timeline_count": len(report.recorded_timeline)
    }
    if ambig:
        res["ambiguous_entity_ids"] = True
    # evidence unabridged requires tuple to list conversion.
    res["evidence"]["duplicate_event_ids"] = list(res["evidence"]["duplicate_event_ids"])
    res["evidence"]["missing_required_fields"] = list(res["evidence"]["missing_required_fields"])
    res["evidence"]["version_gaps"] = list(res["evidence"]["version_gaps"])
    res["evidence"]["notes"] = list(res["evidence"]["notes"])
    return res
