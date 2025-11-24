#!/bin/bash

# Exchange Rate Tracker - Status Script
# This script checks the status of both backend and frontend servers

echo "📊 Exchange Rate Tracker Status"
echo "================================"

# Function to check port status
check_port_status() {
    local port=$1
    local name=$2

    if lsof -Pi :$port -sTCP:LISTEN -t >/dev/null 2>&1; then
        local pid=$(lsof -ti:$port 2>/dev/null)
        echo "✅ $name: Running on port $port (PID: $pid)"
        return 0
    else
        echo "❌ $name: Not running on port $port"
        return 1
    fi
}

# Check backend status
check_port_status 8000 "Backend API"

# Check frontend status
check_port_status 3000 "Frontend UI"

echo ""
echo "🌐 URLs:"
echo "   Backend API: http://localhost:8000"
echo "   Frontend UI: http://localhost:3000"
echo "   API Docs:    http://localhost:8000/docs"

echo ""
echo "📝 Log files:"
if [ -f "logs/backend.log" ]; then
    echo "   Backend:  logs/backend.log"
else
    echo "   Backend:  No log file found"
fi

if [ -f "logs/frontend.log" ]; then
    echo "   Frontend: logs/frontend.log"
else
    echo "   Frontend: No log file found"
fi

echo ""
echo "🔧 Commands:"
echo "   Start:  ./app_run.sh"
echo "   Stop:   ./app_stop.sh"
echo "   Status: ./app_status.sh"
