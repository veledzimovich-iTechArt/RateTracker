#!/bin/bash

# Exchange Rate Tracker - Start Script
# This script starts both the backend and frontend servers

echo "🚀 Starting Exchange Rate Tracker..."

# Function to check if a port is in use
check_port() {
    if lsof -Pi :$1 -sTCP:LISTEN -t >/dev/null ; then
        echo "❌ Port $1 is already in use"
        return 1
    else
        return 0
    fi
}

# Check if ports are available
echo "🔍 Checking if ports are available..."
if ! check_port 8000; then
    echo "Backend port 8000 is already in use. Please stop the existing process or use a different port."
    exit 1
fi

if ! check_port 3000; then
    echo "Frontend port 3000 is already in use. Please stop the existing process or use a different port."
    exit 1
fi

# Create logs directory if it doesn't exist
mkdir -p logs

# Find the correct Python interpreter
PYTHON_CMD=$(which python3)
if [ -z "$PYTHON_CMD" ]; then
    PYTHON_CMD=$(which python)
fi

if [ -z "$PYTHON_CMD" ]; then
    echo "❌ Python not found in PATH"
    exit 1
fi

echo "🐍 Using Python: $PYTHON_CMD"

# Start backend in background
echo "🔧 Starting backend server on port 8000..."
cd backend
nohup $PYTHON_CMD -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload > ../logs/backend.log 2>&1 &
BACKEND_PID=$!
cd ..

# Wait a moment for backend to start
sleep 3

# Check if backend started successfully
if ! kill -0 $BACKEND_PID 2>/dev/null; then
    echo "❌ Failed to start backend server"
    echo "Check logs/backend.log for details"
    exit 1
fi

# Start frontend in background
echo "🎨 Starting frontend server on port 3000..."
cd frontend
nohup npm start > ../logs/frontend.log 2>&1 &
FRONTEND_PID=$!
cd ..

# Wait a moment for frontend to start
sleep 5

# Check if frontend started successfully
if ! kill -0 $FRONTEND_PID 2>/dev/null; then
    echo "❌ Failed to start frontend server"
    echo "Check logs/frontend.log for details"
    kill $BACKEND_PID 2>/dev/null
    exit 1
fi

# Save PIDs to file for stop script
echo $BACKEND_PID > .backend.pid
echo $FRONTEND_PID > .frontend.pid

echo "✅ Exchange Rate Tracker started successfully!"
echo ""
echo "📊 Backend API: http://localhost:8000"
echo "🌐 Frontend UI: http://localhost:3000"
echo "📝 Backend logs: logs/backend.log"
echo "📝 Frontend logs: logs/frontend.log"
echo ""
echo "🛑 To stop the application, run: ./app_stop.sh"
echo "📋 To view logs in real-time:"
echo "   Backend:  tail -f logs/backend.log"
echo "   Frontend: tail -f logs/frontend.log"
