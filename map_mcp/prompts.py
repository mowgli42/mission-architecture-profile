"""Prompt builders: text assembled from repo files only; prompts never run validation."""
from map_mcp.errors import McpToolError
from map_mcp.limits import MAX_JSON_BYTES, MAX_NAME_LEN, check_string_size
from map_mcp.registry import read_allowed

MAX_DESCRIPTION_LEN = 2_000


def _section(path: str, heading: str) -> str:
    """Return the markdown section starting at `heading` up to the next heading of the same or higher level."""
    text = read_allowed(path)
    start = text.find(heading)
    if start == -1:
        raise McpToolError("CONTRACT_FILE_MISSING", f"Section {heading!r} not found in {path}")
    level = len(heading) - len(heading.lstrip("#"))
    lines = text[start:].splitlines()
    out = [lines[0]]
    for line in lines[1:]:
        stripped = line.lstrip("#")
        hashes = len(line) - len(stripped)
        if line.startswith("#") and hashes <= level and stripped.startswith(" "):
            break
        out.append(line)
    return "\n".join(out).strip()


def classify_component(name: str, description: str) -> str:
    check_string_size(name, MAX_NAME_LEN, "name")
    check_string_size(description, MAX_DESCRIPTION_LEN, "description")
    tree = _section("docs/component-taxonomy.md", "## 4. Decision tree")
    checklist = _section("docs/component-taxonomy.md", "### 6.1 Classification checklist")
    return (
        f"Classify the proposed MAP component {name!r}.\n"
        f"Description: {description}\n\n"
        "Run the decision tree, then fill in every field of the checklist. "
        "Keep Isolator, UCI Gateway Capability and operator-gateway distinct.\n\n"
        f"{tree}\n\n{checklist}"
    )


def new_service_workflow(service_name: str) -> str:
    check_string_size(service_name, MAX_NAME_LEN, "service_name")
    workflow = _section("skills/map-skill.md", "## Before Implementing a Service")
    return f"Follow this mandatory MAP workflow, in order, for {service_name!r}:\n\n{workflow}"


def review_event_payload(event_json: str) -> str:
    check_string_size(event_json, MAX_JSON_BYTES, "event_json")
    return (
        "Review the event payload below. Call validate_envelope and "
        "validate_state_transition_event on it, and reconstruct_entity if it is part of an "
        "event sequence. Report only what the tools returned; do not assert conformance "
        "the tools did not check (format checking is off).\n\n"
        f"Event payload:\n{event_json}"
    )
