#!/bin/bash
# Auto-start script for Screw Bot
# This runs automatically on Pi boot

# Wait for system to be ready
sleep 10

# Start pigpio daemon
sudo pigpiod

# Wait a bit
sleep 2

# Navigate to project directory
cd /home/pi/Desktop/Screwbot

# Run the main robot program
python3 robot_final.py

# If robot_final exits, keep script running
while true; do
    sleep 60
done
