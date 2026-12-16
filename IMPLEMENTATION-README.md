# MAP Reference Implementation Artifacts

Canonical code lives under `services/` (not `reference-service/`).

This repository includes:

- Python 3.12 / FastAPI reference services: assignment, task, and platform
- Shared outbox dispatcher with schema validation and dead-letter handling
- Read-only MCP server (`mcp/server.py`) for architecture discovery
- Conformance tests under `tests/conformance/`
- Pure debrief reconstruction under `debrief/`
- AI Skill under `skills/`
- OpenSpec scenarios under `openspec/`

## Install and test

```bash
pip install -r requirements.txt
PYTHONPATH=services/assignment-service/src:services/task-service/src:services/platform-service/src:. \
  python3 -m pytest debrief/test_reconstruct.py tests/conformance -q
```

## Services

Adapters use SQLite. The authoritative state row and outbox event are written in one database transaction. `OutboxDispatcher` publishes asynchronously to a JSONL sink (reference transport).

Schema enforcement is enabled by default on service apps. Tests may pass `enforce_schema=False` only when deliberately testing failure paths.

## MCP

```bash
PYTHONPATH=services/assignment-service/src:services/task-service/src:services/platform-service/src:. \
  python mcp/server.py
```

The MCP server reads repository specifications and caller-supplied event data only; it does not connect to live mission stores.
