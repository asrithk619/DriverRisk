#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python -m risk.worker &
worker_pid=$!
trap 'kill "$worker_pid" 2>/dev/null || true' EXIT
trap 'exit 130' INT TERM
python -m uvicorn risk.api:app --host 127.0.0.1 --port "${PORT:-18082}"
