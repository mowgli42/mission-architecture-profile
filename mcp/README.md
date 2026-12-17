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
| `list_service_contracts` | the service contracts and what each produces, consumes and exposes |
| `get_service_contract` | one contract (front matter + Markdown), the data dictionary or the format README |
| `check_contract_compatibility` | message-consistency check across all contracts, or one producer → consumer pair |
| `lint_contract_draft` | lint a proposed CONTRACT.md against the repo before opening a PR (nothing is written) |

Validators report `format_checked: false`, because uuid and date-time formats are not checked.

## Live reads (Phase B)

Live reads are off by default. When `MAP_MCP_LIVE_MODE` is `loopback` or `gateway`, six more tools are registered. They only send GET requests, never send identity headers, and never follow redirects:
- `get_assignment`, `list_assignments`, `get_task`, `get_platform`
- `preflight_transition`
- `get_live_config`

### Environment Variables
- `MAP_MCP_LIVE_MODE`: `off` (default), `loopback`, or `gateway`.
- `MAP_MCP_ASSIGNMENT_URL`, `MAP_MCP_TASK_URL`, `MAP_MCP_PLATFORM_URL`: Base URLs for services.
- `MAP_MCP_CONNECT_TIMEOUT_S`: (Default 2) Connect timeout.
- `MAP_MCP_READ_TIMEOUT_S`: (Default 5) Read timeout.
- Gateway only options: `MAP_MCP_TLS_CA`, `MAP_MCP_TLS_CLIENT_CERT`, `MAP_MCP_TLS_CLIENT_KEY`.

Every request sends `X-Correlation-ID` (D2). Tools #12–#16 take an optional `correlation_id`. When it is omitted, a uuid4 is generated. Each result's `read` metadata reports `correlation_id` and `correlation_echoed`. The reference services echo a well-formed header.

> **Note**: `gateway` mode is not production-ready until B1–B4 in `docs/mcp-spec-settlement.md` §5 are done. Service GET routes don't check identity yet. The `mcp-reader` identity and the policy union fix are in a separate PR.

### Loopback Example
```bash
export MAP_MCP_LIVE_MODE="loopback"
export MAP_MCP_ASSIGNMENT_URL="http://127.0.0.1:8001"
export MAP_MCP_TASK_URL="http://127.0.0.1:8002"
export MAP_MCP_PLATFORM_URL="http://127.0.0.1:8003"
python mcp/server.py
```

## Resources

`map://docs/{name}`, `map://skill/map-skill`, `map://schemas/{name}`, `map://services/{service}/service-md`, `map://services/{service}/state-model`, `map://openspec/{capability}`, `map://contracts/{name}` (a contract id, `data-dictionary` or `README`). These are allow-list only. Call `list_contracts` for the full list.

## Prompts

`classify_component` (taxonomy decision tree + §6.1 checklist), `new_service_workflow` (MAP skill workflow), `review_event_payload`.

## Tests

```bash
python -m pytest -q tests/mcp_server
```
