#!/usr/bin/env bash
set -euo pipefail
: "${PORT:?}"
: "${API_PORT:?}"
: "${EXTRA_PORT_3:?}"

assert_outbox_health() {
  local listen_port="$1"
  local expected_service="$2"
  curl -fsS "http://127.0.0.1:${listen_port}/health/outbox" | EXPECTED_SERVICE="$expected_service" python3 -c '
import json, os, sys
data = json.load(sys.stdin)
expected = os.environ["EXPECTED_SERVICE"]
assert data.get("service") == expected, data
assert data.get("status") in ("healthy", "degraded"), data
assert "pending_events" in data
'
}

assert_outbox_health "$PORT" "assignment-service"
assert_outbox_health "$API_PORT" "task-service"
assert_outbox_health "$EXTRA_PORT_3" "platform-service"

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH="${ROOT}/services/assignment-service/src:${ROOT}/services/task-service/src:${ROOT}/services/platform-service/src:${ROOT}"

python3 -m pytest tests/mcp_server tests/conformance debrief/test_reconstruct.py \
  --ignore=tests/conformance/test_conformance.py \
  --deselect tests/conformance/test_outbox_dispatcher.py::test_fastapi_lifespan_starts_and_drains_dispatcher \
  -q