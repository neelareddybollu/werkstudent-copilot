#!/usr/bin/env bash
# Werkstudent Copilot: run ./start.sh (macOS / Linux). Press Ctrl+C to stop.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE/backend"
export COPILOT_DATA_DIR="$HERE/data"

PY="$(command -v python3 || command -v python || true)"
if [ -z "$PY" ]; then
  echo "Python is not installed. Install Python 3.11 or newer from https://www.python.org/downloads/"; exit 1
fi
if [ ! -x .venv/bin/python ]; then
  echo "First start: setting up. This takes a minute..."
  "$PY" -m venv .venv
fi
if ! cmp -s requirements.txt .venv/installed-requirements.txt; then
  .venv/bin/python -m pip install --disable-pip-version-check -q -r requirements.txt
  cp requirements.txt .venv/installed-requirements.txt
fi

echo
echo "Werkstudent Copilot is running at http://127.0.0.1:8000"
echo "Your data is in: $COPILOT_DATA_DIR"
echo "Press Ctrl+C to stop it."
( sleep 3; (command -v open >/dev/null && open http://127.0.0.1:8000/) || (command -v xdg-open >/dev/null && xdg-open http://127.0.0.1:8000/) || true ) &
exec .venv/bin/python -m uvicorn copilot.api:app --host 127.0.0.1 --port 8000
