#!/bin/bash

echo "=== Server Status Check ==="
echo

# Check if ports are in use
echo "Checking if ports are in use..."
if lsof -i :5001 &>/dev/null; then
    echo "✅ Port 5001 (Backend) is in use:"
    lsof -i :5001
else
    echo "❌ Port 5001 (Backend) is not in use"
fi

echo

if lsof -i :5173 &>/dev/null; then
    echo "✅ Port 5173 (Frontend) is in use:"
    lsof -i :5173
else
    echo "❌ Port 5173 (Frontend) is not in use"
fi

echo
echo "=== Screen Sessions ==="
screen -list || echo "No screen sessions found"

echo
echo "=== Quick Server Test ==="
echo "Testing backend (5001)..."
if curl -s -o /dev/null -w "%{http_code}" http://localhost:5001 2>/dev/null | grep -q "200"; then
    echo "✅ Backend is responding"
else
    echo "❌ Backend is not responding"
fi

echo "Testing frontend (5173)..."
if curl -s -o /dev/null -w "%{http_code}" http://localhost:5173 2>/dev/null | grep -q "200"; then
    echo "✅ Frontend is responding"
else
    echo "❌ Frontend is not responding"
fi

echo
echo "=== Quick Commands ==="
echo "To start servers manually:"
echo "  Backend:  cd backend && python3.11 src/main.py"
echo "  Frontend: cd frontend && npm run dev"
echo
echo "To view screen sessions:"
echo "  screen -r backend_session"
echo "  screen -r frontend_session"
echo
echo "To kill all sessions:"
echo "  screen -S backend_session -X quit"
echo "  screen -S frontend_session -X quit"
