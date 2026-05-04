#!/bin/bash

# Exit immediately if a command exits with a non-zero status.
set -e

echo "Starting installation of Enhanced AI Classroom Management System with ArcFace integration..."

# Get the directory where the script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$SCRIPT_DIR"
BACKEND_DIR="$PROJECT_ROOT/backend"
FRONTEND_DIR="$PROJECT_ROOT/frontend"

echo "Script location: $SCRIPT_DIR"
echo "Project root: $PROJECT_ROOT"
echo "Backend directory: $BACKEND_DIR"
echo "Frontend directory: $FRONTEND_DIR"

# Debug: List current directory contents
echo "Contents of current directory:"
ls -la "$PROJECT_ROOT"

# Check if directories exist
if [ ! -d "$BACKEND_DIR" ]; then
    echo "Error: Backend directory not found at $BACKEND_DIR"
    echo "Available directories:"
    ls -la "$PROJECT_ROOT" | grep "^d"
    exit 1
fi

if [ ! -d "$FRONTEND_DIR" ]; then
    echo "Error: Frontend directory not found at $FRONTEND_DIR"
    echo "Available directories:"
    ls -la "$PROJECT_ROOT" | grep "^d"
    exit 1
fi

# 1. Backend Setup (ArcFace Integration)
echo "1. Setting up backend..."
cd "$BACKEND_DIR"

# macOS doesn't have build-essential or libopenblas-dev packages
# Use Xcode CLI tools instead
echo "Checking for Xcode Command Line Tools..."
if ! xcode-select -p &>/dev/null; then
    echo "Xcode Command Line Tools not found. Please install them manually:"
    echo "xcode-select --install"
    exit 1
fi

echo "Installing system-level dependencies..."
if command -v brew &>/dev/null; then
    brew update
    brew install cmake openblas lapack python@3.11
else
    echo "Homebrew not found. Please install Homebrew first."
    exit 1
fi

# Check if Python 3.11 is available
if [ ! -f "/opt/homebrew/bin/python3.11" ]; then
    echo "Python 3.11 not found at /opt/homebrew/bin/python3.11"
    echo "Trying alternative paths..."
    if command -v python3.11 &>/dev/null; then
        PYTHON_CMD="python3.11"
    elif command -v python3 &>/dev/null; then
        PYTHON_CMD="python3"
    else
        echo "Python 3 not found. Please install Python 3.11."
        exit 1
    fi
else
    PYTHON_CMD="/opt/homebrew/bin/python3.11"
fi

echo "Using Python: $PYTHON_CMD"

# Ensure pip3 is using the correct Python version
echo "Installing Python dependencies..."
$PYTHON_CMD -m pip install --upgrade pip
$PYTHON_CMD -m pip install -r requirements.txt
$PYTHON_CMD -m pip install insightface onnxruntime

echo "Initializing the database..."
$PYTHON_CMD init_db.py

# 2. Frontend Setup
echo "2. Setting up frontend..."
cd "$FRONTEND_DIR"

# Check if Node.js is available
if ! command -v node &>/dev/null; then
    echo "Node.js not found. Please install Node.js first."
    exit 1
fi

# Check if npm is available
if ! command -v npm &>/dev/null; then
    echo "npm not found. Please install npm first."
    exit 1
fi

echo "Installing Node.js dependencies..."
npm install --legacy-peer-deps

# 3. Kill any existing sessions with the same names
echo "3. Cleaning up any existing server sessions..."
screen -S backend_session -X quit 2>/dev/null || true
screen -S frontend_session -X quit 2>/dev/null || true

# Wait a moment for cleanup
sleep 2

# 4. Start Servers
echo "4. Starting backend and frontend servers..."

# Start backend in a new detached screen session
echo "Starting backend server..."
screen -dmS backend_session bash -c "cd '$BACKEND_DIR' && $PYTHON_CMD src/main.py; exec bash"

# Wait a moment for backend to start
sleep 3

# Start frontend in a new detached screen session
echo "Starting frontend development server..."
screen -dmS frontend_session bash -c "cd '$FRONTEND_DIR' && npm run dev; exec bash"

# Wait a moment for frontend to start
sleep 5

echo "Installation complete!"
echo "Backend is running in a screen session named 'backend_session'."
echo "Frontend is running in a screen session named 'frontend_session'."
echo ""
echo "You can attach to these sessions using:"
echo "  screen -r backend_session"
echo "  screen -r frontend_session"
echo ""
echo "To see all screen sessions: screen -list"
echo ""
echo "The application should be accessible at:"
echo "  Frontend: http://localhost:5173"
echo "  Backend API: http://localhost:5001"
echo ""
echo "Checking if servers are running..."

# Check if servers are running
if lsof -i :5001 &>/dev/null; then
    echo "✅ Backend server is running on port 5001"
else
    echo "❌ Backend server is not running on port 5001"
fi

if lsof -i :5173 &>/dev/null; then
    echo "✅ Frontend server is running on port 5173"
else
    echo "❌ Frontend server is not running on port 5173"
fi

echo ""
echo "If servers are not running, check the screen sessions for errors:"
echo "  screen -r backend_session"
echo "  screen -r frontend_session"
