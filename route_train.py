#!/usr/bin/env python3
"""
Route Training and Recording
Record robot movements and save as routes
"""

import json
import time
import os
from datetime import datetime
import RPi.GPIO as GPIO
import board
import busio
from adafruit_pca9685 import PCA9685
from adafruit_motor import servo

# === CONFIGURATION ===
ROUTE_FOLDER = "recorded_routes"
os.makedirs(ROUTE_FOLDER, exist_ok=True)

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

# === GLOBAL STATE ===
recorded_route = []
recording = False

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

# === DIRECTION CONTROL WITH RECORDING ===
def move_forward(duration=0.5):
    print(f"  → Forward ({duration}s)")
    for m in motors:
        motor_forward(m)
    time.sleep(duration)
    stop_all_motors()
    
    if recording:
        recorded_route.append({'action': 'forward', 'duration': duration})

def move_backward(duration=0.5):
    print(f"  → Backward ({duration}s)")
    for m in motors:
        motor_backward(m)
    time.sleep(duration)
    stop_all_motors()
    
    if recording:
        recorded_route.append({'action': 'backward', 'duration': duration})

def move_left(duration=0.5):
    print(f"  → Left ({duration}s)")
    motor_forward(1)
    motor_forward(3)
    motor_backward(2)
    motor_backward(4)
    time.sleep(duration)
    stop_all_motors()
    
    if recording:
        recorded_route.append({'action': 'left', 'duration': duration})

def move_right(duration=0.5):
    print(f"  → Right ({duration}s)")
    motor_backward(1)
    motor_backward(3)
    motor_forward(2)
    motor_forward(4)
    time.sleep(duration)
    stop_all_motors()
    
    if recording:
        recorded_route.append({'action': 'right', 'duration': duration})

def pivot_left(duration=0.5):
    print(f"  → Pivot Left ({duration}s)")
    motor_backward(1)
    motor_backward(3)
    motor_forward(2)
    motor_forward(4)
    time.sleep(duration)
    stop_all_motors()
    
    if recording:
        recorded_route.append({'action': 'pivot_left', 'duration': duration})

def pivot_right(duration=0.5):
    print(f"  → Pivot Right ({duration}s)")
    motor_forward(1)
    motor_forward(3)
    motor_backward(2)
    motor_backward(4)
    time.sleep(duration)
    stop_all_motors()
    
    if recording:
        recorded_route.append({'action': 'pivot_right', 'duration': duration})

# === ROUTE MANAGEMENT ===
def start_recording():
    global recording, recorded_route
    recording = True
    recorded_route = []
    print("\n🔴 RECORDING STARTED")
    print("Use commands to control robot. Type 'stop' to finish.\n")

def stop_recording():
    global recording
    recording = False
    print("\n⏹ RECORDING STOPPED")
    print(f"Recorded {len(recorded_route)} steps\n")

def save_route(label):
    """Save recorded route to JSON file"""
    if not recorded_route:
        print("✗ No route to save")
        return False
    
    # Sanitize label
    safe_label = "".join(c for c in label if c.isalnum() or c in ('_', '-')).strip()
    if not safe_label:
        safe_label = f"route_{int(time.time())}"
    
    filepath = os.path.join(ROUTE_FOLDER, f"{safe_label}.json")
    
    with open(filepath, 'w') as f:
        json.dump(recorded_route, f, indent=4)
    
    print(f"✓ Route saved: {filepath}")
    print(f"  Steps: {len(recorded_route)}")
    return True

def list_routes():
    """List all saved routes"""
    if not os.path.exists(ROUTE_FOLDER):
        print("No routes folder found")
        return
    
    files = [f.replace('.json', '') for f in os.listdir(ROUTE_FOLDER) if f.endswith('.json')]
    
    if not files:
        print("No saved routes")
        return
    
    print("\n📁 Saved Routes:")
    for i, route_name in enumerate(files, 1):
        filepath = os.path.join(ROUTE_FOLDER, f"{route_name}.json")
        with open(filepath, 'r') as f:
            route = json.load(f)
        print(f"  {i}. {route_name} ({len(route)} steps)")
    print()

def replay_route(label):
    """Load and replay a saved route"""
    filepath = os.path.join(ROUTE_FOLDER, f"{label}.json")
    
    if not os.path.exists(filepath):
        print(f"✗ Route not found: {label}")
        return False
    
    with open(filepath, 'r') as f:
        route = json.load(f)
    
    print(f"\n▶ Replaying route: {label} ({len(route)} steps)")
    
    for i, step in enumerate(route, 1):
        action = step.get('action')
        duration = step.get('duration', 0.5)
        
        print(f"  Step {i}/{len(route)}: {action}")
        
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
        
        time.sleep(0.1)
    
    print("✓ Replay complete\n")
    return True

# === INTERACTIVE MENU ===
def print_menu():
    print("\n" + "="*60)
    print("  ROUTE TRAINING MENU")
    print("="*60)
    print("  1. Start Recording")
    print("  2. Stop Recording")
    print("  3. Save Route")
    print("  4. List Routes")
    print("  5. Replay Route")
    print("  6. Manual Control")
    print("  7. Exit")
    print("="*60)

def manual_control():
    """Manual robot control"""
    print("\n🎮 MANUAL CONTROL MODE")
    print("Commands: w=forward, s=backward, a=left, d=right")
    print("          q=pivot_left, e=pivot_right, x=stop")
    print("Type 'menu' to return to menu\n")
    
    duration = 0.5
    
    while True:
        cmd = input("Command: ").strip().lower()
        
        if cmd == 'menu':
            break
        elif cmd == 'w':
            move_forward(duration)
        elif cmd == 's':
            move_backward(duration)
        elif cmd == 'a':
            move_left(duration)
        elif cmd == 'd':
            move_right(duration)
        elif cmd == 'q':
            pivot_left(duration)
        elif cmd == 'e':
            pivot_right(duration)
        elif cmd == 'x':
            stop_all_motors()
            print("  → Stopped")
        elif cmd.startswith('t'):
            try:
                duration = float(cmd[1:])
                print(f"  Duration set to {duration}s")
            except:
                print("  Usage: t0.5 (set duration to 0.5s)")
        else:
            print("  Unknown command")

# === MAIN ===
def main():
    print("="*60)
    print("  ROUTE TRAINING & RECORDING")
    print("="*60)
    
    setup_gpio()
    
    try:
        while True:
            print_menu()
            choice = input("\nSelect option: ").strip()
            
            if choice == '1':
                start_recording()
                manual_control()
            elif choice == '2':
                stop_recording()
            elif choice == '3':
                label = input("Enter route name: ").strip()
                if label:
                    save_route(label)
                else:
                    print("✗ Invalid name")
            elif choice == '4':
                list_routes()
            elif choice == '5':
                label = input("Enter route name to replay: ").strip()
                if label:
                    replay_route(label)
            elif choice == '6':
                manual_control()
            elif choice == '7':
                print("\nExiting...")
                break
            else:
                print("Invalid option")
    
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
    
    finally:
        stop_all_motors()
        GPIO.cleanup()
        pca.deinit()
        print("✓ Cleanup complete")

if __name__ == '__main__':
    main()
