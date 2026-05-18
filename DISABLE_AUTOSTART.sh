#!/bin/bash
# Script to disable ALL auto-startups

echo "🛑 Disabling all auto-startups..."
echo ""

# Disable screwbot service
echo "→ Disabling screwbot service..."
sudo systemctl disable screwbot 2>/dev/null
sudo systemctl stop screwbot 2>/dev/null

# Disable pipewire auto-start
echo "→ Disabling pipewire auto-start..."
systemctl --user disable pipewire pipewire.socket 2>/dev/null
systemctl --user stop pipewire pipewire.socket 2>/dev/null

# Disable wireplumber auto-start
echo "→ Disabling wireplumber auto-start..."
systemctl --user disable wireplumber 2>/dev/null
systemctl --user stop wireplumber 2>/dev/null

# Kill any running python processes
echo "→ Killing any running python processes..."
sudo pkill -9 python3 2>/dev/null

# Kill rpicam-vid
echo "→ Killing rpicam-vid..."
sudo pkill -9 rpicam-vid 2>/dev/null

echo ""
echo "✓ All auto-startups disabled!"
echo ""
echo "Status check:"
sudo systemctl status screwbot 2>/dev/null | grep -E "(Active|Loaded)" || echo "  screwbot: not found or disabled"
systemctl --user status pipewire 2>/dev/null | grep -E "(Active|Loaded)" || echo "  pipewire: stopped"
systemctl --user status wireplumber 2>/dev/null | grep -E "(Active|Loaded)" || echo "  wireplumber: stopped"

echo ""
echo "✅ You can now run the robot manually:"
echo "   cd ~/Desktop/Screwbot"
echo "   python3 robot_final_working.py"
