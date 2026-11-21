#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."
if [ ! -f frontend/dist/index.html ]; then
  printf '%s\n' 'Build the dashboard once with npm --prefix frontend ci and npm --prefix frontend run build.'
  exit 1
fi
exec "${POLARIS_PYTHON:-python}" -m uvicorn polaris.api:app --host "${POLARIS_HOST:-127.0.0.1}" --port "${POLARIS_PORT:-8765}"
