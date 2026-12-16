# MAP MCP Server

Read-only Model Context Protocol server (stdio) that gives AI coding agents MAP's contracts: rules, SERVICE.md templates, state models, JSON Schemas and OpenSpec specs, plus pure validators over payloads the caller supplies.

## Status

Phase A from `docs/mcp-server.md` / `docs/mcp-build-spec.md`. The entrypoint is `mcp/server.py` and the code lives in `map_mcp/`. It has no network access, no live stores and no commands, and it owns no mission truth. `mcp/` has no `__init__.py` on purpose, so it can't shadow the `mcp` SDK package.

## Run

```bash
pip install -r requirements.txt
python mcp/server.py          # from any cwd; no PYTHONPATH needed
```

MCP client config (Cursor / Claude Desktop style):

```json
{ "mcpServers": { "map": { "command": "python", "args": ["/abs/path/to/mission-architecture-profile/mcp/server.py"] } } }
```

## Tools

All tools return `{"ok": true, ...}` on success, or `{"ok": false, "error": {"code", "message", "details"}}` on failure. A payload that fails validation is still a success (`"ok": true, "valid": false`).

| Tool | Purpose |
|---|---|
| `list_services` | assignment / task / platform with kind, SERVICE.md path, initial state, states |
| `get_rules` | MMA-001 principles |
| `get_service_template` | a service's SERVICE.md |
| `get_state_model` | states, initial and terminal states, transitions, read from each service's `TRANSITIONS` |
| `get_event_schema` | an allow-listed JSON Schema (default: state-transition-event) |
| `list_contracts` | every `map://` resource URI |
| `validate_transition` | is `current → target` allowed for a service |
| `validate_envelope` / `validate_actor` | JSON Schema check of a caller-supplied envelope or actor |
| `validate_state_transition_event` | schema check, plus a transition check when `service_name` is given |
| `reconstruct_entity` | debrief reconstruction from caller-supplied events, with incompleteness evidence |

Validators report `format_checked: false`, because uuid and date-time formats are not checked.

## Resources

`map://docs/{name}`, `map://skill/map-skill`, `map://schemas/{name}`, `map://services/{service}/service-md`, `map://services/{service}/state-model`, `map://openspec/{capability}`. These are allow-list only. Call `list_contracts` for the full list.

## Prompts

`classify_component` (taxonomy decision tree + §6.1 checklist), `new_service_workflow` (MAP skill workflow), `review_event_payload`.

## Tests

```bash
python -m pytest -q tests/mcp_server
```
