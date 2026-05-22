import time
import board
import busio
from adafruit_pca9685 import PCA9685
from adafruit_motor import servo

# Initialize I2C and PCA9685
i2c = busio.I2C(board.SCL, board.SDA)
pca = PCA9685(i2c)
pca.frequency = 50  # 50Hz for servos

# Servo channels - CORRECT MAPPING
GRIPPER_CHANNEL = 0    # Gripper (MG90S)
JOINT1_CHANNEL = 1     # Intermediate arm (MG995)
JOINT2_CHANNEL = 2    # Upper rotating arm above base (MG995)

# Create servo objects
gripper = servo.Servo(pca.channels[GRIPPER_CHANNEL], min_pulse=500, max_pulse=2500)
joint1 = servo.Servo(pca.channels[JOINT1_CHANNEL], min_pulse=500, max_pulse=2500)
joint2 = servo.Servo(pca.channels[JOINT2_CHANNEL], min_pulse=500, max_pulse=2500)

def move_servo_smooth(servo_obj, from_angle, to_angle, step=2, delay=0.02):
    """Smooth servo movement"""
    direction = 1 if to_angle > from_angle else -1
    for angle in range(int(from_angle), int(to_angle) + direction * step, direction * step):
        servo_obj.angle = angle
        time.sleep(delay)
    servo_obj.angle = to_angle

def drop():
    print("Starting drop sequence...")
    
    # Initial positions (holding object) - converted from pigpio
    # pigpio: SERVO1=2400µs, SERVO2=800µs, SERVO3=630µs
    gripper.angle = 6       # 630µs → ~6° (gripper closed)
    joint1.angle = 90      # 2400µs → ~152° (arm raised)
    joint2.angle = 90      # 800µs → ~15° (rotated down)
    time.sleep(0.5)
    
    # Rotate intermediate arm back (800µs → 1760µs = 15° → 126°)
    print("Rotating back...")
    move_servo_smooth(joint2, 15, 80)
    time.sleep(0.5)
    
    # Lower arm (2400µs → 1000µs = 152° → 25°)
    print("Lowering arm...")
    move_servo_smooth(joint1, 60, 25)
    time.sleep(0.5)
    
    # Open gripper (630µs → 1250µs = 6° → 45°)
    print("Opening gripper...")
    move_servo_smooth(gripper, 6, 45)
    time.sleep(1)
    
    # Raise arm again (1000µs → 2400µs = 25° → 152°)
    print("Raising arm...")
    move_servo_smooth(joint1, 25, 152)
    time.sleep(0.5)
    
    # Rotate intermediate arm (1760µs → 800µs = 126° → 15°)
    move_servo_smooth(joint2, 126, 15)
    time.sleep(0.5)
    
    # Close gripper (1250µs → 630µs = 45° → 6°)
    move_servo_smooth(gripper, 45, 6)
    time.sleep(1)
    
    print("Drop complete.")

if __name__ == "__main__":
    try:
        drop()
    finally:
        pca.deinit()