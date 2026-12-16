# Automated Conformance Test Suite

Executable tests that verify MAP reference behavior against OpenSpec intent and JSON Schemas.

## Status

Active (not a stub). Notable coverage:

| Test | Proves |
|------|--------|
| `test_outbox_dispatcher.py` | Publish, retry, dead-letter |
| `test_journal_validation_and_dlq.py` | Schema failures quarantine |
| `test_streaming_wiring_and_policy.py` | Identity/policy + journal watcher |
| `test_three_service_scaffold.py` | Multi-sink merge plumbing |
| `test_mission_thread_resource_unavailable.py` | Real API mission-thread: platform UNAVAILABLE → assignment/task evaluation → reconstruct |

## Run

```bash
PYTHONPATH=services/assignment-service/src:services/task-service/src:services/platform-service/src:. \
  python3 -m pytest tests/conformance debrief/test_reconstruct.py -q
```
