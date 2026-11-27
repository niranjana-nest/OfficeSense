
from collections import Counter
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np

from officesense.inference.plugins.person_detector import PersonDetector
from officesense.spatial.config_loader import load_camera_config
from officesense.spatial.zone_mapper import map_detections_to_zones

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

VIDEO_PATH = "data/videos/office_desks_video.mp4"
CAMERA_ID = "test-camera-01"

OUTPUT_DIR = Path("outputs/tracking_experiments")

# Run all three experiments.
FRAME_STRIDES = [25, 5, 1]

MODEL_IMAGE_SIZE = 640
CONFIDENCE = 0.25

BOX_THICKNESS = 1
TEXT_SCALE = 0.4
TEXT_THICKNESS = 1
ZONE_THICKNESS = 1
POINT_RADIUS = 3

# Diagnostic threshold for overlapping boxes.
DUPLICATE_IOU_THRESHOLD = 0.3


# --------------------------------------------------
# DETECTION DIAGNOSTICS
# --------------------------------------------------

def calculate_iou(box_a, box_b):
    """Calculate intersection over union between two boxes."""

    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b

    x_left = max(ax1, bx1)
    y_top = max(ay1, by1)
    x_right = min(ax2, bx2)
    y_bottom = min(ay2, by2)

    intersection_width = max(0, x_right - x_left)
    intersection_height = max(0, y_bottom - y_top)

    intersection = intersection_width * intersection_height

    area_a = max(0, ax2 - ax1) * max(0, ay2 - ay1)
    area_b = max(0, bx2 - bx1) * max(0, by2 - by1)

    union = area_a + area_b - intersection

    if union == 0:
        return 0.0

    return intersection / union


def find_overlapping_detections(detections):
    """Find pairs of substantially overlapping detections."""

    overlapping_pairs = []

    for i in range(len(detections)):
        for j in range(i + 1, len(detections)):
            detection_a = detections[i]
            detection_b = detections[j]

            iou = calculate_iou(
                detection_a["bbox"],
                detection_b["bbox"],
            )

            id_a = detection_a.get("track_id")
            id_b = detection_b.get("track_id")

            if (
                iou >= DUPLICATE_IOU_THRESHOLD
                and id_a != id_b
            ):
                overlapping_pairs.append(
                    (id_a, id_b, round(iou, 3))
                )

    return overlapping_pairs


# --------------------------------------------------
# DRAWING
# --------------------------------------------------

def draw_zone(frame, zones):
    for zone in zones:
        polygon = np.array(
            zone["coordinates"],
            dtype=np.int32,
        )

        cv2.polylines(
            frame,
            [polygon],
            isClosed=True,
            color=(255, 200, 0),
            thickness=ZONE_THICKNESS,
        )

        cv2.putText(
            frame,
            zone["name"],
            tuple(polygon[0]),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 200, 0),
            1,
        )


def draw_detections(frame, detections):
    inside_count = 0
    outside_count = 0

    for detection in detections:
        x1, y1, x2, y2 = detection["bbox"]

        track_id = detection.get("track_id", "?")
        position = detection["position"]

        inside = bool(detection["zone_ids"])

        if inside:
            color = (0, 200, 0)
            status = "IN ZONE"
            inside_count += 1
        else:
            color = (0, 0, 255)
            status = "OUTSIDE"
            outside_count += 1

        cv2.rectangle(
            frame,
            (x1, y1),
            (x2, y2),
            color,
            BOX_THICKNESS,
        )

        label = f"ID {track_id} | {status}"

        cv2.putText(
            frame,
            label,
            (x1, max(y1 - 8, 15)),
            cv2.FONT_HERSHEY_SIMPLEX,
            TEXT_SCALE,
            color,
            TEXT_THICKNESS,
        )

        point = (
            int(position[0]),
            int(position[1]),
        )

        cv2.circle(
            frame,
            point,
            POINT_RADIUS,
            (0, 255, 255),
            -1,
        )

    return inside_count, outside_count


# --------------------------------------------------
# EXPERIMENT
# --------------------------------------------------

def run_experiment(stride, zones, image_width, image_height): # noqa: PLR0912, PLR0915
    print("\n" + "=" * 55)
    print(f"RUNNING EXPERIMENT: FRAME STRIDE {stride}")
    print("=" * 55)

    cap = cv2.VideoCapture(VIDEO_PATH)

    if not cap.isOpened():
        raise FileNotFoundError(
            f"Could not open video: {VIDEO_PATH}"
        )

    source_fps = cap.get(cv2.CAP_PROP_FPS)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    if width != image_width or height != image_height:
        cap.release()
        raise ValueError(
            "Video dimensions do not match zone configuration."
        )

    output_path = (
        OUTPUT_DIR / f"zone_mapping_stride_{stride}.mp4"
    )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output_fps = source_fps / stride

    writer = cv2.VideoWriter(
        str(output_path),
        cv2.VideoWriter_fourcc(*"mp4v"),
        output_fps,
        (width, height),
    )

    if not writer.isOpened():
        cap.release()
        raise RuntimeError(
            f"Could not create output video: {output_path}"
        )

    # Create a fresh detector for every experiment.
    # This resets the tracker's identity state.
    detector = PersonDetector(confidence=CONFIDENCE)

    frame_number = 0
    processed_frames = 0

    all_track_ids = set()
    track_observations = Counter()

    total_detections = 0
    total_inside = 0
    total_outside = 0

    overlapping_frame_count = 0
    overlapping_pair_count = 0

    start_time = perf_counter()

    try:
        while True:
            success, frame = cap.read()

            if not success:
                break

            # Skip frames according to the selected stride.
            if frame_number % stride != 0:
                frame_number += 1
                continue

            detections = detector.track(
                frame,
                imgsz=MODEL_IMAGE_SIZE,
            )

            mapped = map_detections_to_zones(
                detections,
                zones,
            )

            draw_zone(frame, zones)

            inside_count, outside_count = draw_detections(
                frame,
                mapped,
            )

            overlapping_pairs = find_overlapping_detections(
                mapped
            )

            if overlapping_pairs:
                overlapping_frame_count += 1
                overlapping_pair_count += len(overlapping_pairs)

                cv2.putText(
                    frame,
                    "OVERLAPPING DETECTIONS",
                    (10, 90),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.45,
                    (0, 0, 255),
                    1,
                )

            for detection in mapped:
                track_id = detection.get("track_id")

                if track_id is not None:
                    all_track_ids.add(track_id)
                    track_observations[track_id] += 1

            total_detections += len(mapped)
            total_inside += inside_count
            total_outside += outside_count

            cv2.putText(
                frame,
                f"Stride: {stride} | Frame: {frame_number}",
                (10, 25),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (255, 255, 255),
                1,
            )

            cv2.putText(
                frame,
                f"Detected: {len(mapped)}",
                (10, 50),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (255, 255, 255),
                1,
            )

            cv2.putText(
                frame,
                f"Inside: {inside_count} | Outside: {outside_count}",
                (10, 75),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (255, 255, 255),
                1,
            )

            writer.write(frame)

            processed_frames += 1
            frame_number += 1

            if processed_frames % 50 == 0:
                print(
                    f"Processed {processed_frames} sampled frames"
                )

    finally:
        cap.release()
        writer.release()

    elapsed = perf_counter() - start_time

    processing_fps = (
        processed_frames / elapsed if elapsed else 0
    )

    print("\nEXPERIMENT RESULTS")
    print("-" * 40)
    print(f"Frame stride: {stride}")
    print(f"Processed frames: {processed_frames}")
    print(f"Unique tracking IDs: {len(all_track_ids)}")
    print(f"Total detections: {total_detections}")
    print(f"Inside-zone detections: {total_inside}")
    print(f"Outside-zone detections: {total_outside}")
    print(f"Frames with overlapping boxes: {overlapping_frame_count}")
    print(f"Overlapping detection pairs: {overlapping_pair_count}")
    print(f"Processing time: {elapsed:.2f} seconds")
    print(f"Processing speed: {processing_fps:.2f} FPS")
    print(f"Output video: {output_path}")

    if all_track_ids:
        print("\nTRACK OBSERVATIONS")
        for track_id, count in sorted(track_observations.items()):
            print(f"ID {track_id}: {count} sampled frames")

    return {
        "stride": stride,
        "processed_frames": processed_frames,
        "unique_ids": len(all_track_ids),
        "overlapping_frames": overlapping_frame_count,
        "overlapping_pairs": overlapping_pair_count,
        "processing_time": elapsed,
        "processing_fps": processing_fps,
        "output": output_path,
    }


# --------------------------------------------------
# MAIN
# --------------------------------------------------

def main():
    config = load_camera_config(CAMERA_ID)
    zones = config["polygons"]

    results = []

    for stride in FRAME_STRIDES:
        result = run_experiment(
            stride,
            zones,
            config["image_width"],
            config["image_height"],
        )
        results.append(result)

    print("\n\n" + "=" * 65)
    print("FINAL COMPARISON")
    print("=" * 65)

    print(
        f"{'Stride':<10}"
        f"{'Frames':<12}"
        f"{'Unique IDs':<14}"
        f"{'Overlap frames':<18}"
        f"{'Speed (FPS)':<12}"
    )

    for result in results:
        print(
            f"{result['stride']:<10}"
            f"{result['processed_frames']:<12}"
            f"{result['unique_ids']:<14}"
            f"{result['overlapping_frames']:<18}"
            f"{result['processing_fps']:<12.2f}"
        )

    print("\nAll experiments completed.")


if __name__ == "__main__":
    main()


# import json
# from pathlib import Path

# import cv2
# import numpy as np

# from officesense.inference.plugins.person_detector import PersonDetector
# from officesense.spatial.config_loader import load_camera_config
# from officesense.spatial.zone_mapper import map_detections_to_zones

# VIDEO_PATH = "data/videos/office_desks_video.mp4"
# CAMERA_ID = "test-camera-01"
# OUTPUT_PATH = "outputs/zone_mapping_preview.mp4"


# def main():
#     config = load_camera_config(CAMERA_ID)
#     zones = config["polygons"]

#     detector = PersonDetector()

#     cap = cv2.VideoCapture(VIDEO_PATH)

#     if not cap.isOpened():
#         raise FileNotFoundError(f"Could not open video: {VIDEO_PATH}")

#     width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
#     height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
#     fps = cap.get(cv2.CAP_PROP_FPS)

#     if width != config["image_width"] or height != config["image_height"]:
#         raise ValueError("Video dimensions do not match zone configuration.")

#     output_path = Path(OUTPUT_PATH)
#     output_path.parent.mkdir(parents=True, exist_ok=True)

#     writer = cv2.VideoWriter(
#         str(output_path),
#         cv2.VideoWriter_fourcc(*"mp4v"),
#         fps,
#         (width, height),
#     )

#     if not writer.isOpened():
#         cap.release()
#         raise RuntimeError("Could not create output video.")

#     frame_number = 0

#     try:
#         while True:
#             success, frame = cap.read()

#             if not success:
#                 break

#             # Detect and track people.
#             detections = detector.track(frame, imgsz=640)

#             # Assign people to configured zones.
#             mapped = map_detections_to_zones(detections, zones)

#             inside_count = 0
#             outside_count = 0

#             # Draw configured zone boundaries.
#             for zone in zones:
#                 polygon = np.array(
#                     zone["coordinates"], dtype=np.int32
#                 )

#                 cv2.polylines(
#                     frame,
#                     [polygon],
#                     isClosed=True,
#                     color=(255, 200, 0),
#                     thickness=1,
#                 )

#                 anchor = tuple(polygon[0])
#                 cv2.putText(
#                     frame,
#                     zone["name"],
#                     anchor,
#                     cv2.FONT_HERSHEY_SIMPLEX,
#                     0.5,
#                     (255, 200, 0),
#                     2,
#                 )

#             # Draw person detections and tracking information.
#             for detection in mapped:
#                 x1, y1, x2, y2 = detection["bbox"]
#                 track_id = detection.get("track_id", "?")
#                 position = detection["position"]

#                 inside = bool(detection["zone_ids"])

#                 if inside:
#                     color = (0, 200, 0)
#                     inside_count += 1
#                     status = "IN ZONE"
#                 else:
#                     color = (0, 0, 255)
#                     outside_count += 1
#                     status = "OUTSIDE"

#                 cv2.rectangle(
#                     frame,
#                     (x1, y1),
#                     (x2, y2),
#                     color,
#                     1,
#                 )

#                 label = f"ID {track_id} | {status}"

#                 cv2.putText(
#                     frame,
#                     label,
#                     (x1, max(y1 - 8, 15)),
#                     cv2.FONT_HERSHEY_SIMPLEX,
#                     0.45,
#                     color,
#                     1,
#                 )

#                 # Draw the bottom-centre ground position.
#                 point = (
#                     int(position[0]),
#                     int(position[1]),
#                 )

#                 cv2.circle(
#                     frame,
#                     point,
#                     3,
#                     (0, 255, 255),
#                     -1,
#                 )

#             # Display current counts.
#             cv2.putText(
#                 frame,
#                 f"Detected: {len(mapped)}",
#                 (10, 25),
#                 cv2.FONT_HERSHEY_SIMPLEX,
#                 0.65,
#                 (255, 255, 255),
#                 1,
#             )

#             cv2.putText(
#                 frame,
#                 f"Inside: {inside_count} | Outside: {outside_count}",
#                 (10, 55),
#                 cv2.FONT_HERSHEY_SIMPLEX,
#                 0.65,
#                 (255, 255, 255),
#                 1,
#             )

#             writer.write(frame)

#             frame_number += 1

#             if frame_number % 50 == 0:
#                 print(f"Processed {frame_number} frames")

#     finally:
#         cap.release()
#         writer.release()

#     print(f"\nVisualisation complete: {output_path}")


# if __name__ == "__main__":
#     main()
