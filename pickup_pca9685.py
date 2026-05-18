import time
import board
import busio
from adafruit_pca9685 import PCA9685
from adafruit_motor import servo

# Initialize I2C and PCA9685
i2c = busio.I2C(board.SCL, board.SDA)
pca = PCA9685(i2c)
pca.frequency = 50  # 50Hz for servos

# Servo channels (you said servos are on channels 1-4, but typically 0-2)
# Adjust these channel numbers based on your actual connections
SERVO1_CHANNEL = 1  # Base rotation (MG995)
SERVO2_CHANNEL = 2  # Arm joint (MG995)
SERVO3_CHANNEL = 3  # Gripper (MG90S)

# Create servo objects
servo1 = servo.Servo(pca.channels[SERVO1_CHANNEL], min_pulse=500, max_pulse=2500)
servo2 = servo.Servo(pca.channels[SERVO2_CHANNEL], min_pulse=500, max_pulse=2500)
servo3 = servo.Servo(pca.channels[SERVO3_CHANNEL], min_pulse=500, max_pulse=2500)

def move_servo_smooth(servo_obj, from_angle, to_angle, step=2, delay=0.02):
    """Smooth servo movement"""
    direction = 1 if to_angle > from_angle else -1
    for angle in range(int(from_angle), int(to_angle) + direction * step, direction * step):
        servo_obj.angle = angle
        time.sleep(delay)
    servo_obj.angle = to_angle

def pickup():
    print("Starting pickup sequence...")
    
    # Initial positions (SAFE ANGLES FOR TESTING)
    servo1.angle = 90   # Base position (raised)
    servo2.angle = 120  # Arm position (up)
    servo3.angle = 60   # Gripper open
    time.sleep(0.5)
    
    # Close gripper
    print("Closing gripper...")
    move_servo_smooth(servo3, 60, 30)  # Close gripper
    time.sleep(1)
    
    # Raise arm more
    print("Raising arm...")
    move_servo_smooth(servo1, 90, 135)  # Arm raise higher
    time.sleep(0.5)
    
    # Rotate or lift
    print("Rotating...")
    move_servo_smooth(servo2, 120, 150)  # Rotate up more
    time.sleep(0.5)
    
    print("Pickup complete.")

if __name__ == "__main__":
    try:
        pickup()
    finally:
        pca.deinit()