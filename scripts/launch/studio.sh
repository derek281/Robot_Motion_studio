#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
test -x .venv/bin/python && test -f frontend/dist/index.html || {
  echo 'Install the offline bundle before launching.' >&2
  exit 1
}
exec env -u PYTHONPATH .venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port "${URMS_PORT:-8765}" --ws-max-size 1048576
