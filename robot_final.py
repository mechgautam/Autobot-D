#!/usr/bin/env python3
"""
Final Robot Control - Uses rpicam-vid for VLC streaming + QR scanning
"""

import time
import threading
import json
import os
import subprocess
import socket
import socketserver
import RPi.GPIO as GPIO
import board
import busio
from adafruit_pca9685 import PCA9685
from adafruit_motor import servo
from picamera2 import Picamera2
from pyzbar.pyzbar import decode
import numpy as np

# === CONFIG ===
TCP_PORT = 5001
STREAM_PORT = 8090
ROUTE_FOLDER = "recorded_routes"

# === GLOBAL FLAGS ===
route_executed = False
busy_processing = False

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
    'base': servo.Servo(pca.channels[1], min_pulse=500, max_pulse=2500),
    'joint1': servo.Servo(pca.channels[2], min_pulse=500, max_pulse=2500),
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
    from_angle = servo_obj.angle if servo_obj.angle else 90
    direction = 1 if to_angle > from_angle else -1
    for angle in range(int(from_angle), int(to_angle) + direction * step, direction * step):
        servo_obj.angle = angle
        time.sleep(delay)
    servo_obj.angle = to_angle

def pickup():
    print("→ Pickup sequence...")
    servos['base'].angle = 0
    servos['joint1'].angle = 120
    servos['joint2'].angle = 90
    time.sleep(0.5)
    move_servo_smooth(servos['joint2'], 30)
    time.sleep(1)
    move_servo_smooth(servos['base'], 180)
    time.sleep(0.5)
    move_servo_smooth(servos['joint1'], 30)
    print("✓ Pickup complete")

def drop():
    print("→ Drop sequence...")
    servos['base'].angle = 180
    servos['joint1'].angle = 30
    servos['joint2'].angle = 30
    time.sleep(0.5)
    move_servo_smooth(servos['joint1'], 120)
    time.sleep(0.5)
    move_servo_smooth(servos['base'], 0)
    time.sleep(0.5)
    move_servo_smooth(servos['joint2'], 90)
    time.sleep(1)
    move_servo_smooth(servos['base'], 180)
    print("✓ Drop complete")

def replicate_route(route):
    print(f"→ Executing {len(route)} steps...")
    for i, step in enumerate(route):
        action = step["action"]
        dur = step["duration"]
        print(f"  {i+1}. {action} ({dur}s)")
        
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

# === CAMERA STREAMING ===
def start_camera_stream():
    """Camera will be used by QR scanner, no separate streaming"""
    print("→ Camera will be used for QR scanning")
    print("  (VLC streaming disabled to allow QR scanning)")
    return

# === QR SCANNER ===
def qr_scanner_thread():
    """Scan QR codes using picamera2"""
    global route_executed, busy_processing
    
    print("→ Starting QR scanner...")
    
    try:
        picam2 = Picamera2()
        config = picam2.create_preview_configuration(main={"size": (640, 480), "format": "RGB888"})
        picam2.configure(config)
        picam2.start()
        time.sleep(2)
        print("✓ QR scanner ready")
    except Exception as e:
        print(f"✗ QR scanner failed: {e}")
        return
    
    last_qr = None
    qr_count = 0
    frame_num = 0
    
    try:
        while not route_executed:
            try:
                frame = picam2.capture_array()
                frame_num += 1
                
                if frame_num % 30 == 0:
                    print(f"  Scanning... (frame {frame_num})")
                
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
                else:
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
    global busy_processing, route_executed
    
    if busy_processing:
        print("  Status: BUSY")
        return
    
    safe_label = "".join(c for c in qr_data if c.isalnum() or c in ('_', '-')).strip()
    filepath = os.path.join(ROUTE_FOLDER, f"{safe_label}.json")
    
    if os.path.exists(filepath):
        busy_processing = True
        
        print(f"\n{'='*60}")
        print(f"  EXECUTING: {safe_label}")
        print('='*60)
        
        # Pickup
        pickup()
        
        # Execute route
        with open(filepath) as f:
            route = json.load(f)
        replicate_route(route)
        
        # Drop
        drop()
        
        # Return route
        reverse_file = os.path.join(ROUTE_FOLDER, f"{safe_label}_reverse.json")
        if os.path.exists(reverse_file):
            print("→ Return route...")
            with open(reverse_file) as f:
                route = json.load(f)
            replicate_route(route)
        
        busy_processing = False
        route_executed = True
        
        print(f"\n{'='*60}")
        print("  ✓✓✓ MISSION COMPLETE ✓✓✓")
        print('='*60 + "\n")
    else:
        print(f"  ✗ Route not found: {safe_label}")
        if os.path.exists(ROUTE_FOLDER):
            files = [f.replace('.json', '') for f in os.listdir(ROUTE_FOLDER) if f.endswith('.json')]
            if files:
                print(f"  Available: {', '.join(files)}")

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
    setup_gpio()
    
    try:
        print("\n" + "="*60)
        print("  🤖 SCREW BOT - FINAL VERSION")
        print("="*60)
        print("  Motors: 4x BO (GPIO)")
        print("  Servos: 3x PCA9685")
        print("  Camera: Pi Camera v1.3")
        print("="*60)
        
        os.makedirs(ROUTE_FOLDER, exist_ok=True)
        
        # Start camera stream for VLC
        start_camera_stream()
        time.sleep(2)
        
        # Start QR scanner
        scanner = threading.Thread(target=qr_scanner_thread, daemon=True)
        scanner.start()
        
        # Start TCP server for laptop
        server = TCPServer(('', TCP_PORT), QRHandler)
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        
        print(f"\n→ System ready!")
        print(f"  • VLC stream: tcp/h264://10.59.179.72:{STREAM_PORT}")
        print(f"  • TCP server: port {TCP_PORT}")
        print(f"  • Show QR code to Pi camera")
        print(f"  • Or use laptop: python laptop_qr_sender.py")
        print(f"  • Press Ctrl+C to stop\n")
        
        while not route_executed:
            time.sleep(1)
        
        print("\n→ Mission complete! Press Ctrl+C to exit.\n")
        
        while True:
            time.sleep(1)
    
    except KeyboardInterrupt:
        print("\n\n→ Shutting down...")
    finally:
        stop_all()
        GPIO.cleanup()
        pca.deinit()
        subprocess.run(["pkill", "rpicam-vid"], stderr=subprocess.DEVNULL)
        print("✓ Cleanup complete. Goodbye!\n")
