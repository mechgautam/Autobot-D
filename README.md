# 🤖 Screw Bot - Quick Start Guide

## 📋 Files Overview

### Main Files:
- **`robot_v3.py`** ⭐ - Main robot (Pi camera QR scanning + route execution) - **USE THIS**
- **`start_robot.sh`** - Clean startup script (kills conflicts, starts robot)
- **`web_server.py`** - Web interface (camera, motors, servos, path creator)
- **`route_train.py`** - Manual path recording
- **`laptop_qr_sender.py`** - Use laptop webcam to send QR to Pi
- **`pi_qr_receiver.py`** - Pi receives QR from laptop

### Test Files:
- **`pickup_pca9685.py`** - Test pickup sequence only
- **`drop_pca9685.py`** - Test drop sequence only

### Old Files (DO NOT USE):
- `robot_final.py` - Has camera conflicts (rpicam-vid blocks picamera2)
- `robot_main_v2.py` - Same issue as robot_final.py

---

## 🚀 Quick Start

### 1️⃣ Transfer Files to Pi:
```powershell
cd "C:\Users\ADVIK GAUTAM\Desktop\working"
scp robot_v3.py start_robot.sh pickup_pca9685.py drop_pca9685.py route_train.py web_server.py pi_qr_receiver.py requirements_web.txt pi@10.59.179.72:~/Desktop/Screwbot/
scp -r templates static pi@10.59.179.72:~/Desktop/Screwbot/
ssh pi@10.59.179.72 "chmod +x ~/Desktop/Screwbot/start_robot.sh"
```

### 2️⃣ On Pi - Install Dependencies:
```bash
cd ~/Desktop/Screwbot
pip3 install -r requirements_web.txt --break-system-packages
sudo pigpiod
mkdir -p recorded_routes
```

### 3️⃣ Run the Robot:

**RECOMMENDED - Clean Startup:**
```bash
cd ~/Desktop/Screwbot
bash start_robot.sh
```

**Or Manual Startup:**
```bash
cd ~/Desktop/Screwbot
sudo pkill -9 python3
sudo pkill -9 rpicam-vid
sudo systemctl stop screwbot
python3 robot_v3.py
```

### 4️⃣ Show QR Code to Pi Camera
- Robot will: Pickup → Follow path → Drop
- No VLC streaming (camera used for QR only)

---

## 🎮 Usage Options

### Option A: Use Pi Camera (Main Method) ⭐
```bash
bash start_robot.sh
```
- Scans QR codes with Pi camera
- Executes routes automatically
- **NO VLC streaming** (camera dedicated to QR scanning)

### Option B: Use Laptop Webcam
**On Pi:**
```bash
python3 pi_qr_receiver.py
```

**On Laptop:**
```powershell
cd "C:\Users\ADVIK GAUTAM\Desktop\working"
python laptop_qr_sender.py
```
- Show QR to laptop webcam
- Sends to Pi via TCP

### Option C: Web Interface
```bash
python3 web_server.py
```
Open browser: `http://10.59.179.72:5000`
- View camera feed
- Control motors & servos
- Create paths & generate QR codes

---

## 🧪 Testing Components

### Test Pickup Only:
```bash
python3 pickup_pca9685.py
```

### Test Drop Only:
```bash
python3 drop_pca9685.py
```

### Test Motors:
Use web interface at `http://10.59.179.72:5000`

---

## 📝 Create a Path

### Method 1: Web Interface (Easiest)
1. Run: `python3 web_server.py`
2. Open: `http://10.59.179.72:5000`
3. Use arrow buttons to create path
4. Enter name: `test1`
5. Click "Save Path & Generate QR"
6. Download and print QR code

### Method 2: Manual Recording
```bash
python3 route_train.py
```
- Press W/A/S/D to move
- Press Q to save
- Enter route name

### Method 3: Create Manually
```bash
cd ~/Desktop/Screwbot
echo '[{"action":"forward","duration":1.0,"timestamp":1234567890},{"action":"stop","duration":0,"timestamp":1234567891}]' > recorded_routes/test1.json
```

Then create QR code with text: `test1`

---

## 🔧 Hardware Setup

### Motors (MX1508):
- Motor 1 (Front Left): GPIO 17, 18
- Motor 2 (Front Right): GPIO 22, 23
- Motor 3 (Back Left): GPIO 24, 25
- Motor 4 (Back Right): GPIO 4, 27

### Servos (PCA9685):
- Channel 1: Base rotation
- Channel 2: Joint 1 (lower arm)
- Channel 3: Joint 2 (gripper)

### PCA9685 to Pi:
- VCC → Pin 2 (5V)
- GND → Pin 6 (GND)
- SDA → Pin 3 (GPIO 2)
- SCL → Pin 5 (GPIO 3)

---

## 📱 Commands Cheat Sheet

### On Pi:
```bash
# Start main robot (RECOMMENDED)
cd ~/Desktop/Screwbot
bash start_robot.sh

# Or manual start
sudo pkill -9 python3 rpicam-vid
sudo systemctl stop screwbot
python3 robot_v3.py

# Start web interface
python3 web_server.py

# Test pickup
python3 pickup_pca9685.py

# Test drop
python3 drop_pca9685.py

# Record path
python3 route_train.py
```

### On Laptop:
```powershell
# Transfer files
cd "C:\Users\ADVIK GAUTAM\Desktop\working"
scp robot_v3.py start_robot.sh pi@10.59.179.72:~/Desktop/Screwbot/

# Use laptop webcam
python laptop_qr_sender.py

# Web interface
http://10.59.179.72:5000
```

---

## ✅ System Ready!

**Main Command:**
```bash
cd ~/Desktop/Screwbot && bash start_robot.sh
```

**Web Interface:**
```
http://10.59.179.72:5000
```

**Important Notes:**
- ⚠️ **DO NOT use robot_final.py or robot_main_v2.py** - they have camera conflicts
- ✅ **USE robot_v3.py** - works reliably with Pi camera
- 🔧 **Use start_robot.sh** - automatically cleans up conflicts

---

## 🔄 Auto-Start on Boot (Optional)

To make the robot start automatically when Pi powers on:

### Install Auto-Start:
```bash
cd ~/Desktop/Screwbot
chmod +x install_autostart.sh autostart.sh
./install_autostart.sh
```

### Control Auto-Start:
```bash
# Start now
sudo systemctl start screwbot

# Stop
sudo systemctl stop screwbot

# Check status
sudo systemctl status screwbot

# Disable auto-start
sudo systemctl disable screwbot

# View live logs
sudo journalctl -u screwbot -f
```

After installation, robot will start automatically on every boot! 🔄

---

## 🆘 Troubleshooting

**"Pipeline handler in use by another process"?**
```bash
# The issue: pipewire/wireplumber system services block camera
# Solution: Stop pipewire temporarily

systemctl --user stop pipewire pipewire.socket
systemctl --user stop wireplumber
sleep 2
python3 robot_v3.py

# Or use the startup script (does this automatically)
bash start_robot.sh
```

**"Address already in use" (port 5001)?**
```bash
sudo kill -9 $(lsof -t -i:5001)
python3 robot_v3.py
```

**Camera still blocked?**
```bash
# Check what's using camera
sudo lsof | grep video

# Kill specific process (replace PID with actual number)
sudo kill -9 1608

# Or reboot and start fresh
sudo reboot
```

**Servos not moving?**
```bash
sudo i2cdetect -y 1
# Should show 0x40
```

**Motors not working?**
```bash
# Check GPIO permissions
sudo usermod -a -G gpio pi
```

**Auto-start service blocking camera?**
```bash
# Disable auto-start permanently
sudo systemctl disable screwbot
sudo systemctl stop screwbot
```

**Nuclear option (if nothing works):**
```bash
# Reboot Pi
sudo reboot

# After reboot, immediately run:
cd ~/Desktop/Screwbot
bash start_robot.sh
```

---

**That's it! 🎉**
