# MCP Server — Phase A Build Spec

**Target**: Python 3.13, official `mcp` SDK 1.x (`mcp.server.fastmcp.FastMCP`), stdio transport. Design rationale is in `docs/mcp-server.md`. Do **not** add routes, event types or schemas not in the repo. Do not edit `services/**`, `schemas/**` or `debrief/**`. Phase A needs no changes to them.

## 1. File layout

```
mcp/
  server.py            # thin entrypoint (kept). NO __init__.py in mcp/
  README.md            # update: run command, tool list
map_mcp/               # implementation package (regular package, has __init__.py)
  __init__.py
  bootstrap.py         # ensure_paths(), ROOT
  errors.py            # McpToolError, error_response(), safe_tool decorator
  limits.py            # constants + check helpers
  registry.py          # service registry + allow-lists (resources, schemas)
  tools.py             # pure tool functions (no SDK imports)
  resources.py         # pure resource readers (no SDK imports)
  prompts.py           # pure prompt builders
  app.py               # build_server() -> FastMCP; registers everything
tests/mcp_server/
  (see §9)
openspec/specs/mcp-server/spec.md
```

### Avoiding SDK shadowing

The repo directory `mcp/` has the same name as the SDK package `mcp`.
1. **`mcp/` MUST NOT contain `__init__.py`.** Without it, `mcp/` is only a namespace-package portion, and the import system always prefers a regular package (the SDK in site-packages) even if the repo root is earlier on `sys.path`.
2. Put implementation code in `map_mcp/`, never in `mcp/`. `mcp/server.py` only imports `map_mcp`.
3. **Append** (never insert at index 0) the repo root and service `src` dirs to `sys.path`.
4. Never write `import mcp.server` expecting the local file. Tests load the entrypoint with `importlib.util.spec_from_file_location("map_mcp_entrypoint", ROOT/"mcp"/"server.py")`.
5. Do not add `mcp` to any `tests/` package path. Name the test dir `tests/mcp_server/`.
6. Add a test asserting `import mcp.server.fastmcp` resolves under site-packages after bootstrap (§9).

## 2. Entrypoint and path bootstrap

`mcp/server.py` (works with plain `python mcp/server.py` from the repo root and from any cwd, with no `PYTHONPATH`):

```python
from __future__ import annotations
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.append(str(_ROOT))          # append, not insert(0)

from map_mcp.bootstrap import ensure_paths   # noqa: E402
ensure_paths()                               # adds service src dirs, before any service import

from map_mcp.app import build_server         # noqa: E402

mcp = build_server()

if __name__ == "__main__":
    mcp.run()                                # stdio
```

`map_mcp/bootstrap.py`:
- `ROOT = Path(__file__).resolve().parents[1]`
- `ensure_paths()` appends (if absent) `ROOT`, `ROOT/"services/assignment-service/src"`, `ROOT/"services/task-service/src"` and `ROOT/"services/platform-service/src"`. Idempotent. Imports nothing from services.
- Service modules are imported **lazily inside `registry.py` functions**, after `ensure_paths()`. This is the fix for the existing `ModuleNotFoundError: assignment_service` (imports were before `sys.path` edits).
- Nothing may write to stdout at import time. Logging goes to stderr.

## 3. Registry (`registry.py`)

| Key | SERVICE.md | State-machine module | Kind (from `docs/service-responsibilities.md`) |
|---|---|---|---|
| `assignment` | `services/assignment-service/SERVICE.md` | `assignment_service.domain.state_machine` | `domain_service` |
| `task` | `services/task-service/SERVICE.md` | `task_service.domain.state_machine` | `domain_service` |
| `platform` | `services/platform-service/SERVICE.md` | `platform_service.domain.state_machine` | `platform_domain_service` |

- `normalize_service(name) -> str`: strip whitespace, lowercase, accept `X` or `X-service`; else raise `McpToolError("UNKNOWN_SERVICE")`.
- `transitions(key) -> Mapping[str, tuple[str, ...]]` and `initial_state(key)` read `TRANSITIONS` / `INITIAL_STATE` from the module. **Do not copy the tables.**
- `states(key)` = keys of `TRANSITIONS`. `terminal_states(key)` = states with empty targets.
- `SCHEMAS` allow-list: `event-envelope` → `schemas/common/event-envelope.schema.json`; `actor-context` → `schemas/common/actor-context.schema.json`; `state-transition-event` → `schemas/events/state-transition-event.schema.json`; `mission-event` → `schemas/events/mission-event.schema.json`; `service-contract` → `schemas/contracts/service-contract.schema.json`. `state-transition` is an alias of `state-transition-event`.
- `DOCS` allow-list: `mma-001`, `mma-002`, `component-taxonomy`, `service-responsibilities`, `spiffe-identity`, `standards-routing`, `uci-message-map` → `docs/<file>` as listed in `docs/mcp-server.md` §4.2. `skill/map-skill` → `skills/map-skill.md`.
- All file reads go through one helper `read_allowed(rel_path: str) -> str`. It takes only registry-produced paths, enforces the size cap, uses `encoding="utf-8"`, and maps `FileNotFoundError` → `CONTRACT_FILE_MISSING`.

## 4. Structured error shape and decorator

```python
# success: {"ok": True, ...payload}
# error:
{"ok": False, "error": {"code": "<CODE>", "message": "<human text>", "details": {...} | None}}
```

Codes: `UNKNOWN_SERVICE`, `UNKNOWN_SCHEMA`, `UNKNOWN_RESOURCE`, `MALFORMED_JSON`, `INVALID_INPUT`, `PAYLOAD_TOO_LARGE`, `CONTRACT_FILE_MISSING`, `INTERNAL_ERROR`.

- `McpToolError(code, message, details=None)` is raised inside tools.
- `@safe_tool` catches `McpToolError` → error dict; catches **any other** `Exception` → `INTERNAL_ERROR` with message `"Unexpected server error"`, and logs the traceback to stderr via `logging`. It never returns traceback text or exception reprs.
- Unknown-name errors include `details={"allowed": [...]}`.
- Malformed JSON: `message` includes `json.JSONDecodeError.msg`, `lineno` and `colno` only. It does not echo the payload.

## 5. Limits (`limits.py`)

| Constant | Value | Applies to |
|---|---|---|
| `MAX_JSON_BYTES` | 1_048_576 (UTF-8 encoded length) | `event_json`, `actor_json`, `events_json` |
| `MAX_EVENTS` | 10_000 | length of `events_json` list |
| `MAX_NAME_LEN` | 128 chars | `service_name`, `schema_name`, `entity_id`, `entity_type`, state names, `as_of` |
| `MAX_FILE_BYTES` | 1_048_576 | any file read for resources/tools |

These are build-spec defaults chosen by the architect, not repo-derived. Over limit → `PAYLOAD_TOO_LARGE` (or `INVALID_INPUT` for empty or non-string). Check size **before** `json.loads`.

## 6. Tool signatures (`map_mcp/tools.py`; `app.py` registers each with `@mcp.tool()`)

All tools are `@safe_tool`, take only the listed parameters, and return `dict[str, Any]`. Every success includes `"ok": True`.

| # | Signature | Success shape |
|---|---|---|
| 1 | `list_services() -> dict` | `{"ok":True,"services":[{"name":"assignment","kind":"domain_service","service_md":"services/assignment-service/SERVICE.md","initial_state":"REQUESTED","states":[...]}, ...]}` (all three) |
| 2 | `get_rules() -> dict` | `{"ok":True,"path":"docs/MMA-001-principles.md","content":"<text>"}` |
| 3 | `get_service_template(service_name: str) -> dict` | `{"ok":True,"service":"task","path":"services/task-service/SERVICE.md","content":"<text>"}` |
| 4 | `get_state_model(service_name: str) -> dict` | `{"ok":True,"service":"task","initial_state":"PLANNED","states":[...],"terminal_states":[...],"transitions":{"PLANNED":["ASSIGNED","CANCELLED"],...}}` (tuples → lists) |
| 5 | `get_event_schema(schema_name: str = "state-transition") -> dict` | `{"ok":True,"schema_name":"state-transition-event","path":"schemas/events/state-transition-event.schema.json","schema":{...}}` |
| 6 | `list_contracts() -> dict` | `{"ok":True,"resources":[{"uri":"map://...","description":"...","path":"..."}]}` (static entries plus templates expanded for known names) |
| 7 | `validate_transition(service_name: str, current_state: str, target_state: str) -> dict` | `{"ok":True,"valid":bool,"service":...,"current_state":...,"target_state":...,"reason_code":None\|"NOT_ALLOWED"\|"UNKNOWN_CURRENT_STATE"\|"UNKNOWN_TARGET_STATE","reason":str\|None,"allowed_targets":[...]}` |
| 8 | `validate_envelope(event_json: str) -> dict` | `{"ok":True,"valid":bool,"schema":"event-envelope","error_detail":str\|None,"format_checked":False}` |
| 9 | `validate_actor(actor_json: str) -> dict` | `{"ok":True,"valid":bool,"schema":"actor-context","error_detail":str\|None,"format_checked":False}` |
| 10 | `validate_state_transition_event(event_json: str, service_name: str \| None = None) -> dict` | `{"ok":True,"valid":bool,"schema":"state-transition-event","schema_valid":bool,"transition_valid":bool\|None,"error_detail":str\|None,"transition_detail":{...}\|None,"format_checked":False}` |
| 11 | `reconstruct_entity(entity_id: str, events_json: str, as_of: str \| None = None, entity_type: str \| None = None) -> dict` | `{"ok":True,"entity_id":...,"entity":{...}\|None,"evidence":{...},"causal_links":[[a,b],...],"external_causation_refs":[[a,b],...],"recorded_timeline_count":int}` |

### Rules per tool

- **#2–#5**: `get_*` return content wrapped in a dict. This deliberately changes the legacy bare `str` / bare `dict` returns, because errors must be structured. Tool **names** and argument names are unchanged (`get_rules`, `get_service_template`, `get_state_model`, `get_event_schema`, `validate_transition`, `reconstruct_entity`). The old `{"error": ...}` / `{"valid": False, "reason": "Unknown service"}` shapes are replaced by the standard error object.
- **#5**: `schema_name` accepts the registry keys plus the alias `state-transition`. Unknown → `UNKNOWN_SCHEMA`. The default preserves the old no-arg behavior.
- **#7**: use `assert_allowed_transition` from `services.common.state_machine` and catch `InvalidTransitionError`. Classify first:
  - `current_state` not in `states` → `UNKNOWN_CURRENT_STATE`.
  - `target_state` not in `states` → `UNKNOWN_TARGET_STATE`.
  - Otherwise let `assert_allowed_transition` decide → `NOT_ALLOWED`.
  - Unknown states are **not** a tool error; `ok` stays `true`. Only an unknown *service* is an error.
- **#8–#10**: parse JSON (limits first). The top level must be an object, else `INVALID_INPUT`. Obtain the validator with `build_event_schema_validator(schema_path)` (cached per schema), call it, and on `EventSchemaValidationError` set `valid=False` and `error_detail=str(exc)`.
  - #8 uses the envelope path, #9 the actor path (`DEFAULT_ACTOR_SCHEMA_PATH`), #10 `DEFAULT_EVENT_SCHEMA_PATH`.
  - `error_detail` is one joined string. Do not parse it into fields. Do not modify `schema_validation.py`.
- **#10**: if `service_name` is given, normalize it (unknown → `UNKNOWN_SERVICE`). If `schema_valid` is true, call #7's logic with `transition.from` and `transition.to`. If `schema_valid` is false, `transition_valid=None`. `transition_valid` is also `None` when no `service_name` is given. `transition_detail` is the #7 result minus `ok`. Never infer the service from `entity.type`.
- **#11**:
  1. Parse `events_json`; it must be a JSON list of objects (else `INVALID_INPUT`). Enforce `MAX_EVENTS`.
  2. Import `from debrief.reconstruct import reconstruct_from_events` lazily; call it with `as_of` if given.
  3. Select the entity where `entity_id` matches and, if `entity_type` is given, `entity_type` matches. If several entities share an id and no `entity_type` was given, return the first in dict order and add `"ambiguous_entity_ids": true`. If none match, `entity=None`.
  4. Serialize with `dataclasses.asdict`, converting tuples to lists.
  5. Always include `evidence` unabridged, including `incomplete` and `notes`. An invalid `as_of` raises `ValueError` inside `reconstruct_from_events`; map this to `INVALID_INPUT` by pre-parsing `as_of` via `datetime.fromisoformat(as_of.replace("Z","+00:00"))`. `recorded_timeline_count` is the length of the timeline only; do not return the full timeline.

## 7. Resources and prompts

Pure readers live in `map_mcp/resources.py`; `app.py` registers them with `@mcp.resource(uri)`. Resource URIs follow `docs/mcp-server.md` §4.2.

| URI | Reader | Notes |
|---|---|---|
| `map://docs/{name}` | `read_doc(name)` | `name` ∈ `DOCS` keys (`mma-001`, `mma-002`, `component-taxonomy`, `service-responsibilities`, `spiffe-identity`, `standards-routing`, `uci-message-map`) |
| `map://skill/map-skill` | `read_skill()` | `skills/map-skill.md` |
| `map://schemas/{name}` | `read_schema(name)` | `name` ∈ `SCHEMAS` keys; JSON text |
| `map://services/{service}/service-md` | `read_service_md(service)` | via `normalize_service` |
| `map://services/{service}/state-model` | `read_state_model(service)` | JSON text of tool #4 output |
| `map://openspec/{capability}` | `read_openspec(capability)` | name must match `^[a-z0-9][a-z0-9-]*$` and be an existing immediate subdir of `openspec/specs/` containing `spec.md` |

Rules:
- Readers raise `McpToolError`. FastMCP resources cannot return error dicts, so `app.py` wraps each reader to return a JSON string `{"ok":false,"error":{...}}` on failure (same codes as §4).
- Unknown names → `UNKNOWN_RESOURCE`. Missing file → `CONTRACT_FILE_MISSING`.
- Never join user input into a path; resolve via the registry only.

Prompts (`map_mcp/prompts.py`, registered with `@mcp.prompt()`), each returns `str`:

| Prompt | Args | Content source |
|---|---|---|
| `classify_component` | `name: str`, `description: str` | embeds taxonomy §4 decision tree and §6.1 checklist read from `docs/component-taxonomy.md` |
| `new_service_workflow` | `service_name: str` | embeds the 10-step workflow from `skills/map-skill.md` |
| `review_event_payload` | `event_json: str` | fixed instructions to call `validate_envelope`, `validate_state_transition_event`, `reconstruct_entity` and report only what tools returned |

Prompt args are length-checked (`MAX_NAME_LEN`; `event_json` ≤ `MAX_JSON_BYTES`). Prompts do not run validation themselves.

## 8. `build_server()` (`app.py`)

- `FastMCP("Mission Architecture Profile")`; register tools #1–#11, resources, prompts.
- Registration must not read files (fail-soft at call time).
- Return the FastMCP instance; `run()` is called only by `mcp/server.py`.

## 9. Required test files (`tests/mcp_server/`, no `__init__.py` named `mcp`)

| File | Covers |
|---|---|
| `test_tools_discovery.py` | tools 1–6 happy paths; three services; aliases; tuples→lists |
| `test_tools_validation.py` | tools 7–10: valid, invalid, unknown states, `service_name` transition check, `format_checked` false |
| `test_tools_reconstruct.py` | tool 11: sample events, `as_of`, ambiguity, bad `as_of`, `evidence.incomplete` passthrough |
| `test_errors_limits.py` | every error code; malformed JSON doesn't echo payload; size/count/name limits; no traceback text in `INTERNAL_ERROR` (monkeypatch a failure) |
| `test_resources_security.py` | allow-list only; `..`, absolute, encoded traversal → `UNKNOWN_RESOURCE`; openspec name regex; missing file → `CONTRACT_FILE_MISSING` |
| `test_no_duplicated_transitions.py` | `get_state_model` equals each module's `TRANSITIONS`; grep `map_mcp/` has no transition tables |
| `test_server_inprocess.py` | `build_server()`; list tools/resources/prompts via SDK in-process client; call one tool; `asyncio.run` |
| `test_bootstrap.py` | subprocess `python mcp/server.py` from repo root and another cwd with `PYTHONPATH` unset: stdio `initialize` succeeds; `import mcp.server.fastmcp` resolves to site-packages; stdout carries only protocol |
| `test_prompts.py` | three prompts render; arg limits |

Tests must not depend on `tests/conformance/test_conformance.py` (currently fails collection).

## 10. Acceptance checklist

- [ ] `python mcp/server.py` starts from repo root and other cwd with no `PYTHONPATH`.
- [ ] `mcp/` has no `__init__.py`; implementation in `map_mcp/`.
- [ ] Tools 1–11 registered; legacy names and argument names preserved.
- [ ] `platform` supported everywhere; transition tables read from service modules only.
- [ ] No tool raises; all failures use the §4 error shape with the listed codes.
- [ ] Limits enforced before parsing.
- [ ] Resources allow-list only; no arbitrary paths; no `policies/`, secrets or `.env`.
- [ ] `format_checked: false` reported by validators; `schema_validation.py` unmodified.
- [ ] No network, DB, subprocess, file writes; nothing on stdout but protocol.
- [ ] `mcp/README.md` and `IMPLEMENTATION-README.md` MCP run command updated (no `PYTHONPATH` needed).
- [ ] `pytest tests/mcp_server` passes; existing debrief and conformance tests (excluding the broken collection) still pass.
- [ ] OpenSpec `openspec/specs/mcp-server/spec.md` scenarios each map to a test.
