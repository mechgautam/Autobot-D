#!/usr/bin/env python3
"""
Laptop QR Scanner - Sends QR codes to Pi
Runs on your laptop, uses laptop webcam, sends QR data to Pi via TCP
"""

import cv2
import socket
import time
from pyzbar.pyzbar import decode

# === CONFIG ===
PI_IP = "10.59.179.72"
PI_PORT = 5001

def main():
    print("="*60)
    print("  LAPTOP QR SCANNER")
    print("="*60)
    print(f"  Pi IP: {PI_IP}")
    print(f"  Pi Port: {PI_PORT}")
    print("="*60)
    
    # Open laptop webcam
    print("\n→ Opening laptop webcam...")
    cap = cv2.VideoCapture(0)
    
    if not cap.isOpened():
        print("✗ ERROR: Cannot open webcam!")
        return
    
    print("✓ Webcam opened")
    
    # Connect to Pi
    print(f"→ Connecting to Pi at {PI_IP}:{PI_PORT}...")
    
    last_qr = None
    qr_count = 0
    frame_num = 0
    
    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                print("✗ Failed to read frame")
                time.sleep(0.1)
                continue
            
            frame_num += 1
            
            # Decode QR codes
            decoded = decode(frame)
            
            status_text = "No QR Code"
            color = (0, 0, 255)  # Red
            
            if decoded:
                qr_data = decoded[0].data.decode("utf-8")
                
                # Draw rectangle around QR
                points = decoded[0].polygon
                if len(points) == 4:
                    for i in range(4):
                        pt1 = (points[i].x, points[i].y)
                        pt2 = (points[(i+1)%4].x, points[(i+1)%4].y)
                        cv2.line(frame, pt1, pt2, (0, 255, 0), 3)
                
                # Stability check
                if qr_data == last_qr:
                    qr_count += 1
                else:
                    last_qr = qr_data
                    qr_count = 1
                
                status_text = f"QR: {qr_data} ({qr_count}/3)"
                color = (0, 255, 0)  # Green
                
                # Send to Pi after 3 stable frames
                if qr_count >= 3:
                    try:
                        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                            sock.settimeout(2)
                            sock.connect((PI_IP, PI_PORT))
                            sock.sendall(f"{qr_data}\n".encode('utf-8'))
                            
                            # Wait for ACK
                            response = sock.recv(1024).decode('utf-8').strip()
                            print(f"\n✓ SENT: {qr_data}")
                            print(f"  Pi Response: {response}\n")
                            
                            status_text = f"SENT: {qr_data}"
                            color = (255, 0, 255)  # Magenta
                            
                    except Exception as e:
                        print(f"✗ Connection error: {e}")
                        status_text = f"ERROR: {qr_data}"
                        color = (0, 0, 255)  # Red
                    
                    qr_count = 0
            else:
                last_qr = None
                qr_count = 0
            
            # Display
            cv2.putText(frame, status_text, (10, 30),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
            
            cv2.putText(frame, f"Frame: {frame_num}", (10, 60),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
            
            cv2.putText(frame, "Press 'q' to quit", (10, frame.shape[0] - 10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
            
            cv2.imshow("Laptop QR Scanner - Show QR to camera", frame)
            
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
    
    except KeyboardInterrupt:
        print("\n\n→ Stopping...")
    finally:
        cap.release()
        cv2.destroyAllWindows()
        print("✓ Webcam closed. Goodbye!\n")

if __name__ == "__main__":
    main()
