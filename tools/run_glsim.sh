#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export GENVM_VERSION=v0.6.0-rc19
python_bin="${PYTHON_BIN:-.venv/bin/python}"
sim_bin="${GLSIM_BIN:-.venv/bin/glsim}"
log=$(mktemp)
"$sim_bin" --host 127.0.0.1 --port 42152 --validators 5 --no-browser >"$log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; rm -f "$log"' EXIT
for i in $(seq 1 40); do
    grep -q 'Uvicorn running' "$log" && break
    if ! kill -0 "$pid" 2>/dev/null; then cat "$log" >&2; exit 1; fi
    sleep .25
done
if ! grep -q 'Uvicorn running' "$log"; then cat "$log" >&2; exit 1; fi
"$python_bin" tools/glsim_replay.py || { tail -35 "$log" >&2; exit 1; }
