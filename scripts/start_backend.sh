#!/bin/bash

# Start the FastAPI backend server
echo "Starting FastAPI backend server..."

# Get the script directory and project root
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

cd "$PROJECT_ROOT/backend"

# Find the correct Python interpreter
PYTHON_CMD=$(which python3)
if [ -z "$PYTHON_CMD" ]; then
    PYTHON_CMD=$(which python)
fi

if [ -z "$PYTHON_CMD" ]; then
    echo "❌ Python not found in PATH"
    exit 1
fi

# Start uvicorn server
$PYTHON_CMD -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
