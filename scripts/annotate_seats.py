
import json
from pathlib import Path

import cv2
import numpy as np

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

MIN_POLYGON_POINTS = 3
ESC_KEY = 27

IMAGE_PATH = Path("assets/test_images/office_video2_frame.jpg")
CONFIG_PATH = Path("configs/zones/test-camera-02.json")

WINDOW_NAME = "OfficeSense Seat Annotation"

MAX_DISPLAY_WIDTH = 1100
MAX_DISPLAY_HEIGHT = 700

# --------------------------------------------------
# LOAD IMAGE AND CONFIGURATION
# --------------------------------------------------

image = cv2.imread(str(IMAGE_PATH))

if image is None:
    raise FileNotFoundError(f"Could not load image: {IMAGE_PATH}")

height, width = image.shape[:2]

scale = min(
    MAX_DISPLAY_WIDTH / width,
    MAX_DISPLAY_HEIGHT / height,
    1.0,
)

display_width = int(width * scale)
display_height = int(height * scale)

display_image = cv2.resize(
    image,
    (display_width, display_height),
    interpolation=cv2.INTER_AREA,
)

if not CONFIG_PATH.is_file():
    config = {
        "camera_id": "office-video-2",
        "image_width": width,
        "image_height": height,
        "polygons": [],
    }
else:
    with CONFIG_PATH.open("r", encoding="utf-8") as file:
        config = json.load(file)

    if (
        config["image_width"] != width
        or config["image_height"] != height
    ):
        raise ValueError(
            "Annotation image dimensions do not match camera configuration."
        )

# Preserve existing non-seat polygons.
existing_polygons = config.get("polygons", [])

non_seat_polygons = [
    polygon for polygon in existing_polygons
    if polygon.get("type") != "seat"
]

existing_seats = [
    polygon for polygon in existing_polygons
    if polygon.get("type") == "seat"
]

# --------------------------------------------------
# STATE
# --------------------------------------------------

seats = []
current_points = []

seat_number = 1
save_requested = False


# --------------------------------------------------
# VISUALIZATION
# --------------------------------------------------

def get_display_points(coordinates):
    points = np.array(coordinates, dtype=np.float32)
    return (points * scale).astype(np.int32)


def draw_annotations():
    display = display_image.copy()

    # Draw existing zones and other polygons.
    for polygon in non_seat_polygons:
        points = get_display_points(polygon["coordinates"])

        cv2.polylines(
            display,
            [points],
            True,
            (0, 200, 0),
            2,
        )

        cv2.putText(
            display,
            polygon["name"],
            tuple(points[0]),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.4,
            (0, 200, 0),
            1,
        )

    # Draw completed seats.
    for seat in seats:
        points = get_display_points(seat["coordinates"])

        cv2.polylines(
            display,
            [points],
            True,
            (255, 150, 0),
            2,
        )

        cv2.putText(
            display,
            seat["name"],
            tuple(points[0]),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (255, 150, 0),
            1,
        )

    # Draw current seat points.
    for point in current_points:
        display_point = (
            int(point[0] * scale),
            int(point[1] * scale),
        )

        cv2.circle(
            display,
            display_point,
            4,
            (0, 0, 255),
            -1,
        )

    if len(current_points) > 1:
        points = get_display_points(current_points)

        cv2.polylines(
            display,
            [points],
            False,
            (0, 0, 255),
            2,
        )

    instructions = [
        f"Drawing: Seat {seat_number:02d}",
        "LEFT CLICK: Add point",
        "RIGHT CLICK: Undo last point",
        "ENTER: Finish seat and start next",
        "R: Reset current seat",
        "S: Save all seats",
        "ESC: Exit without saving",
        f"Completed seats: {len(seats)}",
    ]

    y_position = 20

    for instruction in instructions:
        cv2.putText(
            display,
            instruction,
            (10, y_position),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            (0, 0, 0),
            1,
        )

        y_position += 20

    cv2.imshow(WINDOW_NAME, display)


# --------------------------------------------------
# MOUSE INPUT
# --------------------------------------------------

def mouse_callback(event, x, y, flags, param):
    if event == cv2.EVENT_LBUTTONDOWN:
        original_x = int(round(x / scale))
        original_y = int(round(y / scale))

        original_x = max(0, min(original_x, width - 1))
        original_y = max(0, min(original_y, height - 1))

        current_points.append((original_x, original_y))
        draw_annotations()

    elif event == cv2.EVENT_RBUTTONDOWN and current_points:
        current_points.pop()
        draw_annotations()


# --------------------------------------------------
# SAVE CONFIGURATION
# --------------------------------------------------

def save_configuration():
    config["polygons"] = non_seat_polygons + seats

    CONFIG_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with CONFIG_PATH.open("w", encoding="utf-8") as file:
        json.dump(config, file, indent=4)

    print("\nConfiguration saved successfully!")
    print(f"Total polygons: {len(config['polygons'])}")
    print(f"Seats: {len(seats)}")


# --------------------------------------------------
# MAIN
# --------------------------------------------------

def main():
    global seats, seat_number, current_points

    print("\nOfficeSense Seat Annotation")
    print("---------------------------")
    print(f"Camera: {config['camera_id']}")
    print(f"Image: {width} x {height}")
    print(f"Existing seats: {len(existing_seats)}")

    if existing_seats:
        choice = input(
            "Keep existing seats or replace them? [K/R]: "
        ).strip().lower()

        if choice == "k":
            seats = list(existing_seats)

        elif choice == "r":
            seats = []

        else:
            print("Invalid choice. Exiting.")
            return

    seat_number = len(seats) + 1

    cv2.namedWindow(
        WINDOW_NAME,
        cv2.WINDOW_AUTOSIZE,
    )

    cv2.setMouseCallback(
        WINDOW_NAME,
        mouse_callback,
    )

    draw_annotations()

    while True:
        key = cv2.waitKey(20) & 0xFF

        # Finish current seat and automatically begin the next.
        if key in (13, 10):
            if len(current_points) < MIN_POLYGON_POINTS:
                continue

            seat_id = f"seat_{seat_number:02d}"

            seats.append({
                "id": seat_id,
                "name": f"Seat {seat_number:02d}",
                "type": "seat",
                "coordinates": [
                    list(point) for point in current_points
                ],
            })

            print(f"Added {seat_id}")

            current_points.clear()
            seat_number += 1

            draw_annotations()

        # Reset current seat.
        elif key == ord("r"):
            current_points.clear()
            draw_annotations()

        # Save all seats.
        elif key == ord("s"):
            save_configuration()
            break

        # Exit without saving.
        elif key == ESC_KEY:
            print("Changes cancelled.")
            break

        if cv2.getWindowProperty(
            WINDOW_NAME,
            cv2.WND_PROP_VISIBLE,
        ) < 1:
            break

    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
