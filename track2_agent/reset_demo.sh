#!/usr/bin/env bash
# Reset the demo to a clean start: stop both servers, clear outputs, outbox and outcomes, start again.
# Run from the repo root:  bash track2_agent/reset_demo.sh
set -e
cd "$(dirname "$0")/.."
pkill -f "track2_agent/dashboard_server.py" 2>/dev/null || true
pkill -f "mock-api/server.py" 2>/dev/null || true
sleep 1
rm -rf track2_agent/out track2_agent/__pycache__
python3 mock-api/server.py > /tmp/qwell-mock.log 2>&1 &
python3 track2_agent/build_support_data.py > /dev/null
.venv/bin/python track2_agent/dashboard_server.py > /tmp/qwell-dashboard.log 2>&1 &
sleep 2
curl -sf http://127.0.0.1:8787/clock > /dev/null && echo "Mock API:  http://127.0.0.1:8787 (outbox empty)"
curl -sf http://127.0.0.1:8790/api/state > /dev/null && echo "Dashboard: http://127.0.0.1:8790"
echo "Clean start. Next: .venv/bin/python track2_agent/agent.py"
