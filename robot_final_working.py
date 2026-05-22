#!/usr/bin/env python3
"""
FINAL WORKING ROBOT CODE
- Uses ONLY picamera2 for QR scanning
- No VLC streaming (prevents camera conflicts)
- Stops pipewire before starting
"""

import time
import threading
import json
import os
import subprocess
import socketserver
import RPi.GPIO as GPIO
import board
import busio
from adafruit_pca9685 import PCA9685
from adafruit_motor import servo
from picamera2 import Picamera2
from pyzbar.pyzbar import decode

# === CONFIG ===
TCP_PORT = 5001
ROUTE_FOLDER = "recorded_routes"

# === GLOBAL FLAGS ===
busy_processing = False
keep_running = True

# === GPIO MOTOR SETUP ===
motors = {
    1: {'pinA': 17, 'pinB': 18},
    2: {'pinA': 22, 'pinB': 23},
    3: {'pinA': 24, 'pinB': 25},
    4: {'pinA': 4, 'pinB': 27}
}

# === PCA9685 SERVO SETUP ===
i2c = busio.I2C(board.SCL, board.SDA)
pca = PCA9685(i2c)
pca.frequency = 50

servos = {
    'gripper': servo.Servo(pca.channels[0], min_pulse=500, max_pulse=2500),
    'joint1': servo.Servo(pca.channels[1], min_pulse=500, max_pulse=2500),
    'joint2': servo.Servo(pca.channels[3], min_pulse=500, max_pulse=2500)
}

def setup_gpio():
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    for m in motors.values():
        GPIO.setup(m['pinA'], GPIO.OUT)
        GPIO.setup(m['pinB'], GPIO.OUT)
        GPIO.output(m['pinA'], GPIO.LOW)
        GPIO.output(m['pinB'], GPIO.LOW)
    print("✓ GPIO initialized")

# === MOTOR FUNCTIONS ===
def motor_forward(m):
    GPIO.output(motors[m]['pinA'], GPIO.HIGH)
    GPIO.output(motors[m]['pinB'], GPIO.LOW)

def motor_backward(m):
    GPIO.output(motors[m]['pinA'], GPIO.LOW)
    GPIO.output(motors[m]['pinB'], GPIO.HIGH)

def stop_motor(m):
    GPIO.output(motors[m]['pinA'], GPIO.LOW)
    GPIO.output(motors[m]['pinB'], GPIO.LOW)

def stop_all():
    for m in motors:
        stop_motor(m)

def move_forward(dur):
    for m in motors: motor_forward(m)
    time.sleep(dur)
    stop_all()

def move_backward(dur):
    for m in motors: motor_backward(m)
    time.sleep(dur)
    stop_all()

def pivot_left(dur):
    motor_forward(1)
    motor_forward(3)
    motor_backward(2)
    motor_backward(4)
    time.sleep(dur)
    stop_all()

def pivot_right(dur):
    motor_backward(1)
    motor_backward(3)
    motor_forward(2)
    motor_forward(4)
    time.sleep(dur)
    stop_all()

# === SERVO FUNCTIONS ===
def move_servo_smooth(servo_obj, to_angle, step=2, delay=0.02):
    """Smooth servo movement with safety bounds"""
    # Clamp angles to valid range
    to_angle = max(0, min(180, to_angle))
    from_angle = servo_obj.angle if servo_obj.angle else 90
    from_angle = max(0, min(180, from_angle))
    
    direction = 1 if to_angle > from_angle else -1
    for angle in range(int(from_angle), int(to_angle) + direction * step, direction * step):
        servo_obj.angle = max(0, min(180, angle))
        time.sleep(delay)
    servo_obj.angle = to_angle

def pickup():
    print("→ Pickup sequence...")
    
    # Initial positions (EXACT conversion from working pigpio)
    # pigpio: SERVO1=1000µs, SERVO2=1760µs, SERVO3=1250µs
    servos['joint1'].angle = 45       # SERVO1: 1000µs → 45°
    servos['joint2'].angle = 113      # SERVO2: 1760µs → 113°
    servos['gripper'].angle = 68      # SERVO3: 1250µs → 68°
    time.sleep(0.5)
    
    # SERVO3: 1250→630µs (Gripper close)
    print("  Closing gripper...")
    move_servo_smooth(servos['gripper'], 12)  # 630µs → 12°
    time.sleep(1)
    
    # SERVO1: 1000→2400µs (Arm raise)
    print("  Raising arm...")
    move_servo_smooth(servos['joint1'], 171)  # 2400µs → 171°
    time.sleep(0.5)
    
    # SERVO2: 1760→800µs (Rotate or lift)
    print("  Rotating...")
    move_servo_smooth(servos['joint2'], 27)  # 800µs → 27°
    time.sleep(0.5)
    
    print("✓ Pickup complete")

def drop():
    print("→ Drop sequence...")
    
    # Initial positions (EXACT conversion from working pigpio)
    # pigpio: SERVO1=2400µs, SERVO2=800µs, SERVO3=630µs
    servos['joint1'].angle = 171      # SERVO1: 2400µs → 171°
    servos['joint2'].angle = 27       # SERVO2: 800µs → 27°
    servos['gripper'].angle = 12      # SERVO3: 630µs → 12°
    time.sleep(0.5)
    
    # SERVO2: 800→1760µs (Rotate or lift)
    print("  Rotating back...")
    move_servo_smooth(servos['joint2'], 113)  # 1760µs → 113°
    time.sleep(0.5)
    
    # SERVO1: 2400→1000µs (Arm lower)
    print("  Lowering arm...")
    move_servo_smooth(servos['joint1'], 45)  # 1000µs → 45°
    time.sleep(0.5)
    
    # SERVO3: 630→1250µs (Gripper open)
    print("  Opening gripper...")
    move_servo_smooth(servos['gripper'], 68)  # 1250µs → 68°
    time.sleep(1)
    
    # SERVO1: 1000→2400µs (Arm raise)
    print("  Raising arm...")
    move_servo_smooth(servos['joint1'], 171)  # 2400µs → 171°
    time.sleep(0.5)
    
    # SERVO2: 1760→800µs (Rotate)
    move_servo_smooth(servos['joint2'], 27)  # 800µs → 27°
    time.sleep(0.5)
    
    # SERVO3: 1250→630µs (Gripper close)
    move_servo_smooth(servos['gripper'], 12)  # 630µs → 12°
    time.sleep(1)
    
    print("✓ Drop complete")

def replicate_route(route):
    print(f"→ Executing {len(route)} steps...")
    for i, step in enumerate(route):
        action = step["action"]
        dur = step["duration"]
        print(f"{i+1}. {action} ({dur}s)")
        
        if action == "forward":
            move_forward(dur)
        elif action == "backward":
            move_backward(dur)
        elif action == "pivot_left":
            pivot_left(dur)
        elif action == "pivot_right":
            pivot_right(dur)
        elif action == "stop":
            stop_all()
        
        time.sleep(0.5)
    stop_all()
    print("✓ Route complete")

# === QR SCANNER ===
def qr_scanner_thread():
    """Scan QR codes using picamera2 ONLY - CONTINUOUS SCANNING"""
    global busy_processing
    
    print("→ Starting QR scanner...")
    
    try:
        picam2 = Picamera2()
        config = picam2.create_preview_configuration(main={"size": (640, 480), "format": "RGB888"})
        picam2.configure(config)
        picam2.start()
        time.sleep(2)
        print("✓ QR scanner ready (continuous mode)")
    except Exception as e:
        print(f"✗ QR scanner failed: {e}")
        return
    
    last_qr = None
    qr_count = 0
    
    try:
        while keep_running:
            try:
                frame = picam2.capture_array()
                decoded = decode(frame)
                
                if decoded and not busy_processing:
                    qr_data = decoded[0].data.decode("utf-8")
                    
                    if qr_data == last_qr:
                        qr_count += 1
                    else:
                        last_qr = qr_data
                        qr_count = 1
                    
                    if qr_count >= 3:
                        print(f"\n✓✓✓ QR DETECTED: {qr_data} ✓✓✓\n")
                        process_qr(qr_data)
                        qr_count = 0
                        last_qr = None
                else:
                    if not busy_processing:
                        last_qr = None
                        qr_count = 0
                
                time.sleep(0.2)
            except Exception as e:
                print(f"Frame error: {e}")
                time.sleep(0.5)
    finally:
        picam2.stop()
        print("✓ QR scanner stopped")

def process_qr(qr_data):
    """Process detected QR code"""
    global busy_processing
    
    if busy_processing:
        print("Status: BUSY")
        return
    
    safe_label = "".join(c for c in qr_data if c.isalnum() or c in ('_', '-')).strip()
    filepath = os.path.join(ROUTE_FOLDER, f"{safe_label}.json")
    
    if os.path.exists(filepath):
        busy_processing = True
        
        print(f"\n{'='*60}")
        print(f"EXECUTING: {safe_label}")
        print('='*60)
        
        # Pickup
        pickup()
        
        # Execute route
        with open(filepath) as f:
            route = json.load(f)
        replicate_route(route)
        
        # Drop
        drop()
        
        print(f"\n{'='*60}")
        print("✓✓✓ MISSION COMPLETE ✓✓✓")
        print('='*60)
        print("→ Ready for next QR code...\n")
        
        busy_processing = False
    else:
        print(f"✗ Route not found: {safe_label}")
        if os.path.exists(ROUTE_FOLDER):
            files = [f.replace('.json', '') for f in os.listdir(ROUTE_FOLDER) if f.endswith('.json')]
            if files:
                print(f"Available: {', '.join(files)}")

# === TCP SERVER (for laptop QR sender) ===
class QRHandler(socketserver.BaseRequestHandler):
    def handle(self):
        try:
            data = self.request.recv(1024).decode('utf-8').strip()
            print(f"\n✓ Received from laptop: {data}")
            self.request.sendall(b"ACK_RECEIVED\n")
            process_qr(data)
        except Exception as e:
            print(f"✗ TCP Error: {e}")

class TCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True

# === MAIN ===
if __name__ == "__main__":
    # Stop pipewire to free camera
    print("→ Stopping pipewire services...")
    subprocess.run(["systemctl", "--user", "stop", "pipewire", "pipewire.socket"], 
                   stderr=subprocess.DEVNULL)
    subprocess.run(["systemctl", "--user", "stop", "wireplumber"], 
                   stderr=subprocess.DEVNULL)
    time.sleep(1)
    
    setup_gpio()
    
    try:
        print("\n" + "="*60)
        print("🤖 SCREW BOT - FINAL VERSION")
        print("="*60)
        print("Motors: 4x BO (GPIO)")
        print("Servos: 3x PCA9685")
        print("Camera: Pi Camera v1.3")
        print("="*60)
        print("→ Camera will be used for QR scanning")
        print("  (VLC streaming disabled to allow QR scanning)")
        
        os.makedirs(ROUTE_FOLDER, exist_ok=True)
        
        # Start QR scanner
        scanner = threading.Thread(target=qr_scanner_thread, daemon=True)
        scanner.start()
        time.sleep(3)
        
        # Start TCP server for laptop
        server = TCPServer(('', TCP_PORT), QRHandler)
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        
        print(f"\n→ System ready!")
        print(f"• TCP server: port {TCP_PORT}")
        print(f"• Show QR code to Pi camera")
        print(f"• Scanner will run continuously")
        print(f"• Or use laptop: python laptop_qr_sender.py")
        print(f"• Press Ctrl+C to stop\n")
        
        # Keep running until Ctrl+C
        while keep_running:
            time.sleep(1)
    
    except KeyboardInterrupt:
        print("\n\n→ Shutting down...")
        keep_running = False
    finally:
        stop_all()
        GPIO.cleanup()
        pca.deinit()
        print("✓ Cleanup complete. Goodbye!\n")
