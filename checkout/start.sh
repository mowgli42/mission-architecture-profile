#!/usr/bin/env bash
# Start MAP reference services on assigned checkout ports (127.0.0.1 only).
set -euo pipefail
: "${CHECKOUT_ARTIFACTS:?}"
: "${PORT:?}"
: "${API_PORT:?}"
: "${EXTRA_PORT_3:?}"
: "${LOOP_ROOT:?}"

# shellcheck source=/dev/null
source "${LOOP_ROOT}/scripts/checkout/_lib.sh"

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

export PYTHONPATH="${ROOT}/services/assignment-service/src:${ROOT}/services/task-service/src:${ROOT}/services/platform-service/src:${ROOT}"

export ASSIGNMENT_SERVICE_DB="${CHECKOUT_ARTIFACTS}/assignment-service.db"
export TASK_SERVICE_DB="${CHECKOUT_ARTIFACTS}/task-service.db"
export PLATFORM_SERVICE_DB="${CHECKOUT_ARTIFACTS}/platform-service.db"
export ASSIGNMENT_SERVICE_SINK="${CHECKOUT_ARTIFACTS}/assignment-service.jsonl"
export TASK_SERVICE_SINK="${CHECKOUT_ARTIFACTS}/task-service.jsonl"
export PLATFORM_SERVICE_SINK="${CHECKOUT_ARTIFACTS}/platform-service.jsonl"

pids_file="${CHECKOUT_ARTIFACTS}/pids.txt"
: >"$pids_file"

start_uvicorn() {
  local listen_port="$1"
  local app_target="$2"
  python3 -m uvicorn "$app_target" --host 127.0.0.1 --port "$listen_port" \
    >>"${CHECKOUT_ARTIFACTS}/uvicorn.log" 2>&1 &
  echo $! >>"$pids_file"
}

# PORT → assignment-service; API_PORT → task-service; EXTRA_PORT_3 → platform-service
start_uvicorn "$PORT" "assignment_service.main:app"
start_uvicorn "$API_PORT" "task_service.main:app"
start_uvicorn "$EXTRA_PORT_3" "platform_service.main:app"

wait_for_port "$PORT" 30
wait_for_port "$API_PORT" 30
wait_for_port "$EXTRA_PORT_3" 30