#!/usr/bin/env bash
set -euo pipefail
pids_file="${CHECKOUT_ARTIFACTS:-}/pids.txt"
[[ -f "$pids_file" ]] || exit 0

while read -r pid; do
  [[ -n "$pid" ]] || continue
  kill "$pid" 2>/dev/null || true
done <"$pids_file"

sleep 0.5

while read -r pid; do
  [[ -n "$pid" ]] || continue
  if kill -0 "$pid" 2>/dev/null; then
    kill -9 "$pid" 2>/dev/null || true
  fi
done <"$pids_file"