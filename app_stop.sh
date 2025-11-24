#!/bin/bash

# Exchange Rate Tracker - Stop Script
# This script stops both the backend and frontend servers

echo "🛑 Stopping Exchange Rate Tracker..."

# Function to stop process by PID
stop_process() {
    local pid=$1
    local name=$2

    if [ -f "$pid" ]; then
        local process_id=$(cat "$pid")
        if kill -0 $process_id 2>/dev/null; then
            echo "🔧 Stopping $name (PID: $process_id)..."
            kill $process_id
            sleep 2

            # Force kill if still running
            if kill -0 $process_id 2>/dev/null; then
                echo "⚡ Force stopping $name..."
                kill -9 $process_id
            fi
            echo "✅ $name stopped"
        else
            echo "⚠️  $name process not running"
        fi
        rm -f "$pid"
    else
        echo "⚠️  No PID file found for $name"
    fi
}

# Stop backend
stop_process ".backend.pid" "Backend"

# Stop frontend
stop_process ".frontend.pid" "Frontend"

# Also kill any remaining processes on the ports (fallback)
echo "🔍 Checking for remaining processes on ports 8000 and 3000..."

# Kill processes on port 8000 (backend)
BACKEND_PROCESSES=$(lsof -ti:8000 2>/dev/null)
if [ ! -z "$BACKEND_PROCESSES" ]; then
    echo "🔧 Killing remaining backend processes on port 8000..."
    echo $BACKEND_PROCESSES | xargs kill -9 2>/dev/null
fi

# Kill processes on port 3000 (frontend)
FRONTEND_PROCESSES=$(lsof -ti:3000 2>/dev/null)
if [ ! -z "$FRONTEND_PROCESSES" ]; then
    echo "🔧 Killing remaining frontend processes on port 3000..."
    echo $FRONTEND_PROCESSES | xargs kill -9 2>/dev/null
fi

# Clean up any remaining node processes from npm start
NODE_PROCESSES=$(pgrep -f "npm start" 2>/dev/null)
if [ ! -z "$NODE_PROCESSES" ]; then
    echo "🔧 Killing remaining npm processes..."
    echo $NODE_PROCESSES | xargs kill -9 2>/dev/null
fi

# Clean up any remaining uvicorn processes
UVICORN_PROCESSES=$(pgrep -f "uvicorn main:app" 2>/dev/null)
if [ ! -z "$UVICORN_PROCESSES" ]; then
    echo "🔧 Killing remaining uvicorn processes..."
    echo $UVICORN_PROCESSES | xargs kill -9 2>/dev/null
fi

echo "✅ Exchange Rate Tracker stopped successfully!"
echo ""
echo "📝 Log files are preserved in the logs/ directory"
echo "🚀 To start again, run: ./app_run.sh"
