#!/usr/bin/env python3
"""
Web Interface Server for Raspberry Pi Robot
Provides motor control, servo control, camera feed, and path generation
"""

import os
import json
import time
import threading
from flask import Flask, render_template, Response, jsonify, request
from flask_cors import CORS
import RPi.GPIO as GPIO
import board
import busio
from adafruit_pca9685 import PCA9685
from adafruit_motor import servo
import qrcode
from io import BytesIO
import base64
from picamera2 import Picamera2
from picamera2.encoders import H264Encoder
from picamera2.outputs import FileOutput
import io

# === FLASK APP ===
app = Flask(__name__)
CORS(app)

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

# Correct servo channels
SERVO_CHANNELS = {
    'gripper': 0,   # Gripper on channel 0
    'joint1': 1,    # Intermediate arm on channel 1
    'joint2': 3,    # Upper rotating arm on channel 3
}

servos_obj = {}
for name, channel in SERVO_CHANNELS.items():
    servos_obj[name] = servo.Servo(pca.channels[channel], min_pulse=500, max_pulse=2500)
    servos_obj[name].angle = 90  # Initialize to neutral position

# === CAMERA ===
camera = None
camera_lock = threading.Lock()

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

# === MOTOR CONTROL FUNCTIONS ===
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
    for m in motors:
        motor_forward(m)
    time.sleep(duration)
    stop_all_motors()

def move_backward(duration=0.5):
    for m in motors:
        motor_backward(m)
    time.sleep(duration)
    stop_all_motors()

def move_left(duration=0.5):
    motor_forward(1)
    motor_forward(3)
    motor_backward(2)
    motor_backward(4)
    time.sleep(duration)
    stop_all_motors()

def move_right(duration=0.5):
    motor_backward(1)
    motor_backward(3)
    motor_forward(2)
    motor_forward(4)
    time.sleep(duration)
    stop_all_motors()

# === SERVO CONTROL ===
def set_servo_angle(servo_name, angle):
    """Set servo to specific angle (0-180)"""
    if servo_name in servos_obj:
        angle = max(0, min(180, angle))  # Clamp to 0-180
        servos_obj[servo_name].angle = angle
        return True
    return False

def move_servo_smooth(servo_name, to_angle, step=2, delay=0.02):
    """Smooth servo movement"""
    if servo_name not in servos_obj:
        return False
    
    servo_obj = servos_obj[servo_name]
    from_angle = servo_obj.angle if servo_obj.angle is not None else 90
    to_angle = max(0, min(180, to_angle))
    
    direction = 1 if to_angle > from_angle else -1
    for angle in range(int(from_angle), int(to_angle) + direction * step, direction * step):
        servo_obj.angle = angle
        time.sleep(delay)
    servo_obj.angle = to_angle
    return True

# === CAMERA FUNCTIONS ===
def get_camera():
    global camera
    with camera_lock:
        if camera is None:
            try:
                camera = Picamera2()
                config = camera.create_preview_configuration(main={"size": (640, 480), "format": "RGB888"})
                camera.configure(config)
                camera.start()
                time.sleep(2)  # Camera warm-up
                print("✓ Camera started")
            except Exception as e:
                print(f"✗ Camera error: {e}")
                camera = None
        return camera

def release_camera():
    global camera
    with camera_lock:
        if camera is not None:
            try:
                camera.stop()
                camera = None
                print("✓ Camera stopped")
            except:
                pass

def generate_frames():
    """Generator for video streaming using picamera2"""
    cam = get_camera()
    if cam is None:
        return
    
    try:
        while True:
            try:
                # Capture frame
                frame = cam.capture_array()
                
                # Convert RGB to BGR for JPEG encoding
                import cv2
                frame_bgr = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
                
                # Add timestamp
                timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
                cv2.putText(frame_bgr, timestamp, (10, frame_bgr.shape[0] - 10),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
                
                # Encode frame
                ret, buffer = cv2.imencode('.jpg', frame_bgr)
                frame_bytes = buffer.tobytes()
                
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
            except Exception as e:
                print(f"Frame error: {e}")
                time.sleep(0.1)
    finally:
        pass  # Don't release camera here

# === QR CODE GENERATION ===
def generate_qr_code(data):
    """Generate QR code and return as base64 image"""
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    
    # Convert to base64
    buffered = BytesIO()
    img.save(buffered, format="PNG")
    img_str = base64.b64encode(buffered.getvalue()).decode()
    return img_str

# === ROUTES ===
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/video_feed')
def video_feed():
    """Video streaming route"""
    return Response(generate_frames(),
                   mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/api/camera/start', methods=['POST'])
def start_camera():
    get_camera()
    return jsonify({'status': 'success', 'message': 'Camera started'})

@app.route('/api/camera/stop', methods=['POST'])
def stop_camera():
    release_camera()
    return jsonify({'status': 'success', 'message': 'Camera stopped'})

@app.route('/api/motor/test', methods=['POST'])
def test_motor():
    """Test individual motor"""
    data = request.json
    motor_num = data.get('motor')
    direction = data.get('direction')  # 'forward', 'backward', 'stop'
    duration = data.get('duration', 1.0)
    
    if motor_num not in motors:
        return jsonify({'status': 'error', 'message': 'Invalid motor number'})
    
    if direction == 'forward':
        motor_forward(motor_num)
        time.sleep(duration)
        stop_motor(motor_num)
    elif direction == 'backward':
        motor_backward(motor_num)
        time.sleep(duration)
        stop_motor(motor_num)
    elif direction == 'stop':
        stop_motor(motor_num)
    
    return jsonify({'status': 'success', 'message': f'Motor {motor_num} {direction}'})

@app.route('/api/direction', methods=['POST'])
def control_direction():
    """Control robot direction"""
    data = request.json
    direction = data.get('direction')
    duration = data.get('duration', 0.5)
    
    if direction == 'forward':
        move_forward(duration)
    elif direction == 'backward':
        move_backward(duration)
    elif direction == 'left':
        move_left(duration)
    elif direction == 'right':
        move_right(duration)
    elif direction == 'stop':
        stop_all_motors()
    else:
        return jsonify({'status': 'error', 'message': 'Invalid direction'})
    
    return jsonify({'status': 'success', 'message': f'Moved {direction}'})

@app.route('/api/servo/set', methods=['POST'])
def set_servo():
    """Set servo angle - REAL-TIME"""
    data = request.json
    servo_name = data.get('servo')
    angle = data.get('angle')
    
    if servo_name not in servos_obj:
        return jsonify({'status': 'error', 'message': 'Invalid servo name'})
    
    try:
        angle = max(0, min(180, int(angle)))
        servos_obj[servo_name].angle = angle
        return jsonify({'status': 'success', 'servo': servo_name, 'angle': angle})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/api/servo/test', methods=['POST'])
def test_servo():
    """Test servo with predefined sequence"""
    data = request.json
    servo_name = data.get('servo')
    
    if servo_name not in servos_obj:
        return jsonify({'status': 'error', 'message': 'Invalid servo name'})
    
    # Test sequence: 90 -> 0 -> 180 -> 90
    try:
        move_servo_smooth(servo_name, 90)
        time.sleep(0.5)
        move_servo_smooth(servo_name, 0)
        time.sleep(0.5)
        move_servo_smooth(servo_name, 180)
        time.sleep(0.5)
        move_servo_smooth(servo_name, 90)
        return jsonify({'status': 'success', 'message': f'Servo {servo_name} test complete'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/api/path/save', methods=['POST'])
def save_path():
    """Save path as JSON and generate QR code"""
    data = request.json
    label = data.get('label', 'path_' + str(int(time.time())))
    path = data.get('path', [])
    
    # Sanitize label
    safe_label = "".join(c for c in label if c.isalnum() or c in ('_', '-')).strip()
    if not safe_label:
        safe_label = 'path_' + str(int(time.time()))
    
    # Save JSON
    filepath = os.path.join(ROUTE_FOLDER, f"{safe_label}.json")
    with open(filepath, 'w') as f:
        json.dump(path, f, indent=4)
    
    # Generate QR code
    qr_image = generate_qr_code(safe_label)
    
    return jsonify({
        'status': 'success',
        'message': f'Path saved as {safe_label}',
        'label': safe_label,
        'qr_code': qr_image,
        'filepath': filepath
    })

@app.route('/api/path/list', methods=['GET'])
def list_paths():
    """List all saved paths"""
    files = []
    if os.path.exists(ROUTE_FOLDER):
        for f in os.listdir(ROUTE_FOLDER):
            if f.endswith('.json'):
                files.append(f.replace('.json', ''))
    return jsonify({'status': 'success', 'paths': files})

@app.route('/api/path/load', methods=['POST'])
def load_path():
    """Load a saved path"""
    data = request.json
    label = data.get('label')
    
    filepath = os.path.join(ROUTE_FOLDER, f"{label}.json")
    if not os.path.exists(filepath):
        return jsonify({'status': 'error', 'message': 'Path not found'})
    
    with open(filepath, 'r') as f:
        path = json.load(f)
    
    return jsonify({'status': 'success', 'path': path, 'label': label})

@app.route('/api/status', methods=['GET'])
def get_status():
    """Get system status"""
    cam_active = False
    if camera is not None:
        try:
            cam_active = camera.started
        except:
            cam_active = False
    
    return jsonify({
        'status': 'success',
        'motors': {str(k): v['name'] for k, v in motors.items()},
        'servos': list(SERVO_CHANNELS.keys()),
        'camera_active': cam_active
    })

# === CLEANUP ===
def cleanup():
    print("\nCleaning up...")
    stop_all_motors()
    release_camera()
    GPIO.cleanup()
    pca.deinit()
    print("Cleanup complete")

# === MAIN ===
if __name__ == '__main__':
    try:
        print("="*60)
        print("  ROBOT WEB INTERFACE SERVER")
        print("="*60)
        setup_gpio()
        print("✓ Server ready")
        print("\nAccess the interface at:")
        print("  http://<PI_IP>:5000")
        print("\nPress Ctrl+C to stop")
        print("="*60)
        
        app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)
    except KeyboardInterrupt:
        print("\n\nShutting down...")
    finally:
        cleanup()
