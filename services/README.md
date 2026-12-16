# MAP reference services (canonical)

This directory is the **authoritative** reference implementation for MAP service patterns.

| Path | Role |
|------|------|
| `common/` | Shared outbox dispatcher, identity boundary, policy, schema validation, transition helper |
| `task-service/` | Task lifecycle: create, get, transition (versioned), atomic outbox |
| `assignment-service/` | Assignment lifecycle: create, get, list-by-asset, transition, atomic outbox |
| `platform-service/` | Platform availability: create, get, transition, atomic outbox |

## Defaults

- Schema enforcement at the dispatcher boundary is **on** (`enforce_schema=True`) unless a test explicitly disables it.
- State + outbox rows are written in one SQLite transaction.
- Events conform to `schemas/events/state-transition-event.schema.json`.

## Run / test

```bash
pip install -r requirements.txt
PYTHONPATH=services/assignment-service/src:services/task-service/src:services/platform-service/src:. \
  python3 -m pytest debrief/test_reconstruct.py tests/conformance -q
```
