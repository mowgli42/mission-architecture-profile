# MAP MCP Server

Model Context Protocol server that exposes MAP schemas, OpenSpec requirements, and architecture guidance to AI coding agents.

## Status

Implemented in `mcp/server.py` (architecture rules, service templates, state models, event schema, transition validation helpers). It is intentionally **informational** until domain contracts stabilize further (see issue #13).

## Tools (current)

- `get_rules` — MMA-001 principles
- `get_service_template` — SERVICE.md for assignment / task
- `get_state_model` / `validate_transition` — allowed transitions
- `get_event_schema` — state-transition JSON Schema
- `reconstruct_entity` — reconstruct from caller-supplied events (no DB)

## Run

```bash
PYTHONPATH=services/assignment-service/src:services/task-service/src:services/platform-service/src:. \
  python mcp/server.py
```
