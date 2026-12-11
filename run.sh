#!/usr/bin/env bash
# Starts the LibreOffice plugin (ai-serve starts it through its manifest); it starts LibreOffice itself when a tool
# needs it.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
# netfix/sitecustomize.py (a copy of ai-serve's sdk/netfix): short connect tries per address -- see that file
export PYTHONPATH="$PWD/netfix${PYTHONPATH:+:$PYTHONPATH}"
[ -x .venv/bin/python ] || { echo "Run ./setup.sh first." >&2; exit 1; }
exec .venv/bin/python -m uvicorn libreoffice_plugin.app:app --host 127.0.0.1 --port "${PORT:-8105}"
