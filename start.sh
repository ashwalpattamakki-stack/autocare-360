#!/bin/sh
# Starts AutoCare 360 on this computer, using simulated AWS.
set -e
cd "$(dirname "$0")/backend"
[ -d .venv ] || python3 -m venv .venv
.venv/bin/python -m pip install -q -r requirements.txt
echo "Open http://localhost:8000 (press Ctrl+C here to stop)"
.venv/bin/python -m uvicorn app.main:app --port 8000
