#!/bin/bash
# Install auto-start service for Screw Bot

echo "Installing Screw Bot auto-start service..."

# Create systemd service file
sudo tee /etc/systemd/system/screwbot.service > /dev/null <<EOF
[Unit]
Description=Screw Bot Robot Control
After=network.target

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/Desktop/Screwbot
ExecStart=/bin/bash /home/pi/Desktop/Screwbot/autostart.sh
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

# Make autostart script executable
chmod +x /home/pi/Desktop/Screwbot/autostart.sh

# Reload systemd
sudo systemctl daemon-reload

# Enable service to start on boot
sudo systemctl enable screwbot.service

echo ""
echo "✓ Auto-start installed!"
echo ""
echo "Commands:"
echo "  Start now:    sudo systemctl start screwbot"
echo "  Stop:         sudo systemctl stop screwbot"
echo "  Status:       sudo systemctl status screwbot"
echo "  Disable:      sudo systemctl disable screwbot"
echo "  View logs:    sudo journalctl -u screwbot -f"
echo ""
echo "Robot will now start automatically on boot!"
