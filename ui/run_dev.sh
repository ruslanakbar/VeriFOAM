#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

if [ -f "../.venv/bin/activate" ]; then
  # Use the repository-local virtual environment described in README.md.
  source "../.venv/bin/activate"
fi

# Start backend in the background
(cd backend && python -m uvicorn app.main:app --reload --port 8000) &
BACKEND_PID=$!

# Start frontend in the background
(cd frontend && npm run dev -- --port 5173) &
FRONTEND_PID=$!

# Trap signals to kill background processes on exit
trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null" EXIT INT TERM

echo "VeriFoam UI is starting..."
echo "Backend: http://localhost:8000"
echo "Frontend: http://localhost:5173"

wait
