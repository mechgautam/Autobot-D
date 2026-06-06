#!/usr/bin/env python3
"""
QR Code Scanner and Route Executor
Scans QR codes and executes saved routes
"""

import json
import time
import os
from picamera2 import Picamera2
from pyzbar import pyzbar
import cv2
import RPi.GPIO as GPIO
import board
import busio
from adafruit_pca9685 import PCA9685
from adafruit_motor import servo

# === CONFIGURATION ===
ROUTE_FOLDER = "recorded_routes"
SCAN_INTERVAL = 2  # seconds between scans

# === GPIO MOTOR SETUP ===
motors = {
    1: {'pinA': 17, 'pinB': 18, 'name': 'Front Left'},
    2: {'pinA': 22, 'pinB': 23, 'name': 'Front Right'},
    3: {'pinA': 24, 'pinB': 25, 'name': 'Back Left'},
    4: {'pinA': 4, 'pinB': 27, 'name': 'Back Right'}
}

# === PCA9685 SERVO SETUP ===
i2c = busio.I2C(board.SCL, board.SDA)
pca = PCA9685(i2c)
pca.frequency = 50

SERVO_CHANNELS = {
    'gripper': 0,
    'joint1': 1,
    'joint2': 3,
}

servos_obj = {}
for name, channel in SERVO_CHANNELS.items():
    servos_obj[name] = servo.Servo(pca.channels[channel], min_pulse=500, max_pulse=2500)
    servos_obj[name].angle = 90

# === GPIO INITIALIZATION ===
def setup_gpio():
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    for m in motors.values():
        GPIO.setup(m['pinA'], GPIO.OUT)
        GPIO.setup(m['pinB'], GPIO.OUT)
        GPIO.output(m['pinA'], GPIO.LOW)
        GPIO.output(m['pinB'], GPIO.LOW)
    print("✓ GPIO initialized")

# === MOTOR CONTROL ===
def motor_forward(motor_num):
    if motor_num in motors:
        m = motors[motor_num]
        GPIO.output(m['pinA'], GPIO.HIGH)
        GPIO.output(m['pinB'], GPIO.LOW)

def motor_backward(motor_num):
    if motor_num in motors:
        m = motors[motor_num]
        GPIO.output(m['pinA'], GPIO.LOW)
        GPIO.output(m['pinB'], GPIO.HIGH)

def stop_motor(motor_num):
    if motor_num in motors:
        m = motors[motor_num]
        GPIO.output(m['pinA'], GPIO.LOW)
        GPIO.output(m['pinB'], GPIO.LOW)

def stop_all_motors():
    for motor_num in motors:
        stop_motor(motor_num)

# === DIRECTION CONTROL ===
def move_forward(duration=0.5):
    print(f"  → Moving forward for {duration}s")
    for m in motors:
        motor_forward(m)
    time.sleep(duration)
    stop_all_motors()

def move_backward(duration=0.5):
    print(f"  → Moving backward for {duration}s")
    for m in motors:
        motor_backward(m)
    time.sleep(duration)
    stop_all_motors()

def move_left(duration=0.5):
    print(f"  → Moving left for {duration}s")
    motor_forward(1)
    motor_forward(3)
    motor_backward(2)
    motor_backward(4)
    time.sleep(duration)
    stop_all_motors()

def move_right(duration=0.5):
    print(f"  → Moving right for {duration}s")
    motor_backward(1)
    motor_backward(3)
    motor_forward(2)
    motor_forward(4)
    time.sleep(duration)
    stop_all_motors()

def pivot_left(duration=0.5):
    print(f"  → Pivoting left for {duration}s")
    motor_backward(1)
    motor_backward(3)
    motor_forward(2)
    motor_forward(4)
    time.sleep(duration)
    stop_all_motors()

def pivot_right(duration=0.5):
    print(f"  → Pivoting right for {duration}s")
    motor_forward(1)
    motor_forward(3)
    motor_backward(2)
    motor_backward(4)
    time.sleep(duration)
    stop_all_motors()

# === QR CODE SCANNING ===
def scan_qr_code(camera):
    """Scan for QR codes in camera frame"""
    frame = camera.capture_array()
    
    # Convert to grayscale for better detection
    gray = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)
    
    # Detect QR codes
    qr_codes = pyzbar.decode(gray)
    
    if qr_codes:
        for qr in qr_codes:
            data = qr.data.decode('utf-8')
            print(f"📱 QR Code detected: {data}")
            return data
    
    return None

# === ROUTE EXECUTION ===
def load_route(label):
    """Load route from JSON file"""
    filepath = os.path.join(ROUTE_FOLDER, f"{label}.json")
    
    if not os.path.exists(filepath):
        print(f"✗ Route file not found: {filepath}")
        return None
    
    with open(filepath, 'r') as f:
        route = json.load(f)
    
    print(f"✓ Loaded route: {label} ({len(route)} steps)")
    return route

def execute_route(route):
    """Execute a route (list of movement commands)"""
    print(f"\n🚀 Executing route with {len(route)} steps...")
    
    for i, step in enumerate(route, 1):
        action = step.get('action')
        duration = step.get('duration', 0.5)
        
        print(f"Step {i}/{len(route)}: {action} ({duration}s)")
        
        if action == 'forward':
            move_forward(duration)
        elif action == 'backward':
            move_backward(duration)
        elif action == 'left':
            move_left(duration)
        elif action == 'right':
            move_right(duration)
        elif action == 'pivot_left':
            pivot_left(duration)
        elif action == 'pivot_right':
            pivot_right(duration)
        elif action == 'stop':
            stop_all_motors()
        else:
            print(f"  ⚠ Unknown action: {action}")
        
        time.sleep(0.1)  # Small delay between steps
    
    print("✓ Route execution complete!\n")

# === MAIN LOOP ===
def main():
    print("="*60)
    print("  QR CODE SCANNER & ROUTE EXECUTOR")
    print("="*60)
    
    setup_gpio()
    
    # Initialize camera
    print("Initializing camera...")
    camera = Picamera2()
    config = camera.create_preview_configuration(main={"size": (640, 480), "format": "RGB888"})
    camera.configure(config)
    camera.start()
    time.sleep(2)
    print("✓ Camera ready")
    
    print("\n📷 Scanning for QR codes...")
    print("Point camera at QR code with route label")
    print("Press Ctrl+C to stop\n")
    
    last_scanned = None
    
    try:
        while True:
            # Scan for QR code
            qr_data = scan_qr_code(camera)
            
            if qr_data and qr_data != last_scanned:
                last_scanned = qr_data
                
                # Load and execute route
                route = load_route(qr_data)
                
                if route:
                    execute_route(route)
                    print("Waiting for next QR code...\n")
                else:
                    print(f"⚠ No route found for: {qr_data}\n")
            
            time.sleep(SCAN_INTERVAL)
    
    except KeyboardInterrupt:
        print("\n\nStopping scanner...")
    
    finally:
        stop_all_motors()
        camera.stop()
        GPIO.cleanup()
        pca.deinit()
        print("✓ Cleanup complete")

if __name__ == '__main__':
    main()
