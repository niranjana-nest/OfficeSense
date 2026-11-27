from pathlib import Path

import cv2

from officesense.inference.plugins.person_detector import PersonDetector
from officesense.spatial.zone_mapper import map_detections_to_zones
from officesense.spatial.config_loader import load_camera_config

VIDEO_PATH = "data/videos/office_desks_video.mp4"

# Load camera zone configuration
config = load_camera_config("test-camera-01")
zones = config["polygons"]

# Initialize person detector
detector = PersonDetector()

# Open recorded video
cap = cv2.VideoCapture(VIDEO_PATH)

if not cap.isOpened():
    raise FileNotFoundError(f"Could not open video: {VIDEO_PATH}")

frame_number = 0

while True:
    success, frame = cap.read()

    if not success:
        break

    # Process every 25th frame
    if frame_number % 25 == 0:
        detections = detector.process(frame)

        mapped_detections = map_detections_to_zones(
            detections, zones
        )

        inside_count = sum(
            bool(detection["zone_ids"])
            for detection in mapped_detections
        )

        print(
            f"Frame {frame_number}: "
            f"Detected {len(detections)} people | "
            f"Inside office zone: {inside_count}"
        )

    frame_number += 1

cap.release()

print("\nZone mapping test completed.")
