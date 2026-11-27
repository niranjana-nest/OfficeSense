
import time

import cv2

from officesense.inference.plugins.person_detector import PersonDetector


def run_experiment(imgsz):
    video_path = "data/videos/office_video2.mp4"

    cap = cv2.VideoCapture(video_path)

    if not cap.isOpened():
        raise RuntimeError(f"Could not open video: {video_path}")

    detector = PersonDetector()
    detection_counts = []
    unique_track_ids = set()

    start_time = time.perf_counter()

    try:
        while True:
            success, frame = cap.read()

            if not success:
                break

            detections = detector.track(frame, imgsz=imgsz)
            detection_counts.append(len(detections))

            for detection in detections:
                track_id = detection.get("track_id")

                if track_id is not None:
                    unique_track_ids.add(track_id)

    finally:
        cap.release()

    elapsed_time = time.perf_counter() - start_time
    total_frames = len(detection_counts)

    return {
        "resolution": imgsz,
        "frames": total_frames,
        "average_detections": sum(detection_counts) / total_frames,
        "minimum_detections": min(detection_counts),
        "maximum_detections": max(detection_counts),
        "unique_track_ids": len(unique_track_ids),
        "processing_time": elapsed_time,
        "processing_fps": total_frames / elapsed_time,
    }


def main():
    for imgsz in (640, 1280):
        print(f"\nRunning experiment at imgsz={imgsz}...")

        results = run_experiment(imgsz)

        print("\nResults:")
        for key, value in results.items():
            print(f"{key}: {value}")


if __name__ == "__main__":
    main()
