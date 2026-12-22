#!/usr/bin/env bash
# Porneste Credit Risk Studio pe Linux sau macOS (de exemplu pe o masina virtuala).
#   ./scripts/start.sh          -> doar local (127.0.0.1:8000)
#   ./scripts/start.sh --lan    -> accesibil din retea (0.0.0.0:8000)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$ROOT/.venv/bin/python"
HOST=127.0.0.1
[ "${1:-}" = "--lan" ] && HOST=0.0.0.0
if [ ! -x "$PY" ]; then echo "Mediul .venv lipseste. Vezi docs/INSTALARE.md, pasul 2."; exit 1; fi
if [ ! -f "$ROOT/artifacts/models/registry.json" ]; then
  echo "Modelele nu sunt antrenate. Vezi docs/INSTALARE.md, pasul 4."; exit 1
fi
cd "$ROOT"
echo "Credit Risk Studio porneste pe http://$HOST:${PORT:-8000}"
exec "$PY" -m uvicorn crs.api:app --app-dir src --host "$HOST" --port "${PORT:-8000}"
