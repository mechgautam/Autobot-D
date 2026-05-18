#!/bin/bash
# Clean startup script for robot_v3.py

echo "🤖 Starting Screw Bot..."
echo ""

# Kill any existing processes that might block camera or port
echo "→ Cleaning up existing processes..."
sudo pkill -9 python3 2>/dev/null
sudo pkill -9 rpicam-vid 2>/dev/null
sudo systemctl stop screwbot 2>/dev/null

# Stop pipewire temporarily (it blocks camera access)
echo "→ Stopping pipewire services..."
systemctl --user stop pipewire pipewire.socket 2>/dev/null
systemctl --user stop wireplumber 2>/dev/null

# Wait for cleanup
sleep 2

# Check if port 5001 is free
if lsof -Pi :5001 -sTCP:LISTEN -t >/dev/null 2>&1 ; then
    echo "✗ Port 5001 still in use. Killing process..."
    sudo kill -9 $(lsof -t -i:5001) 2>/dev/null
    sleep 1
fi

echo "✓ Cleanup complete"
echo ""

# Start the robot
cd ~/Desktop/Screwbot
python3 robot_v3.py

# Restart pipewire after robot exits (optional)
# systemctl --user start pipewire wireplumber
