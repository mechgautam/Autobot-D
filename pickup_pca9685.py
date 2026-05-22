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
GRIPPER_CHANNEL = 0    # Gripper (MG90S) - was SERVO3
JOINT1_CHANNEL = 1     # Intermediate arm (MG995) - was SERVO1
JOINT2_CHANNEL = 3     # Upper rotating arm above base (MG995) - was SERVO2

# Create servo objects
gripper = servo.Servo(pca.channels[GRIPPER_CHANNEL], min_pulse=500, max_pulse=2500)
joint1 = servo.Servo(pca.channels[JOINT1_CHANNEL], min_pulse=500, max_pulse=2500)
joint2 = servo.Servo(pca.channels[JOINT2_CHANNEL], min_pulse=500, max_pulse=2500)

def move_servo_smooth(servo_obj, from_angle, to_angle, step=2, delay=0.02):
    """Smooth servo movement with safety bounds"""
    # Clamp angles to valid range
    from_angle = max(0, min(180, from_angle))
    to_angle = max(0, min(180, to_angle))
    
    direction = 1 if to_angle > from_angle else -1
    for angle in range(int(from_angle), int(to_angle) + direction * step, direction * step):
        servo_obj.angle = max(0, min(180, angle))
        time.sleep(delay)
    servo_obj.angle = to_angle

def pickup():
    print("Starting pickup sequence...")
    
    # Initial position (home/raised)
    gripper.angle = 30      # Open
    joint1.angle = 15       # Up
    joint2.angle = 70       # Up
    time.sleep(0.5)
    
    # Lower to pickup position
    print("Lowering to pickup...")
    move_servo_smooth(joint2, 70, 90)  # Lower joint2
    time.sleep(0.3)
    move_servo_smooth(joint1, 15, 90)  # Lower joint1
    time.sleep(0.5)
    
    # Close gripper to grab
    print("Closing gripper...")
    move_servo_smooth(gripper, 30, 1)  # Close
    time.sleep(1)
    
    # Raise back up
    print("Raising arm...")
    move_servo_smooth(joint1, 90, 15)  # Raise joint1
    time.sleep(0.3)
    move_servo_smooth(joint2, 90, 70)  # Raise joint2
    time.sleep(0.5)
    
    print("Pickup complete.")

if __name__ == "__main__":
    try:
        pickup()
    finally:
        pca.deinit()