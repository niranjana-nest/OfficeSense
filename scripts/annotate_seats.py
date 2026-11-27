import json
from pathlib import Path

import cv2
import numpy as np

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

MIN_POLYGON_POINTS = 3
ESC_KEY = 27

IMAGE_PATH = Path("assets/test_images/office_desks_frame.jpg")
CONFIG_PATH = Path("configs/zones/test-camera-01.json")

WINDOW_NAME = "OfficeSense Seat Annotation"

image = cv2.imread(str(IMAGE_PATH))

if image is None:
    raise FileNotFoundError(f"Could not load image: {IMAGE_PATH}")

height, width = image.shape[:2]

if not CONFIG_PATH.is_file():
    raise FileNotFoundError(
        f"Camera configuration not found: {CONFIG_PATH}"
    )

with CONFIG_PATH.open("r", encoding="utf-8") as file:
    config = json.load(file)

if (
    config["image_width"] != width
    or config["image_height"] != height
):
    raise ValueError(
        "Annotation image dimensions do not match camera configuration."
    )

# Preserve all existing non-seat polygons.
existing_polygons = config.get("polygons", [])

non_seat_polygons = [
    polygon
    for polygon in existing_polygons
    if polygon.get("type") != "seat"
]

existing_seats = [
    polygon
    for polygon in existing_polygons
    if polygon.get("type") == "seat"
]


# --------------------------------------------------
# STATE
# --------------------------------------------------

seats = []
current_points = []

current_name = ""
current_id = ""


# --------------------------------------------------
# VISUALIZATION
# --------------------------------------------------

def draw_annotations():
    display = image.copy()

    # Draw existing zones and other non-seat polygons.
    for polygon in non_seat_polygons:
        points = np.array(
            polygon["coordinates"],
            dtype=np.int32,
        )

        cv2.polylines(
            display,
            [points],
            isClosed=True,
            color=(0, 200, 0),
            thickness=2,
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

    # Draw existing seats and newly created seats.
    for seat in seats:
        points = np.array(
            seat["coordinates"],
            dtype=np.int32,
        )

        cv2.polylines(
            display,
            [points],
            isClosed=True,
            color=(255, 150, 0),
            thickness=2,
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

    # Draw the seat currently being created.
    for point in current_points:
        cv2.circle(
            display,
            point,
            4,
            (0, 0, 255),
            -1,
        )

    if len(current_points) > 1:
        points = np.array(
            current_points,
            dtype=np.int32,
        )

        cv2.polylines(
            display,
            [points],
            isClosed=False,
            color=(0, 0, 255),
            thickness=2,
        )

    instructions = [
        f"Drawing: {current_name}",
        "LEFT CLICK: Add point",
        "RIGHT CLICK: Undo last point",
        "ENTER: Finish seat polygon",
        "R: Reset current polygon",
        "ESC: Cancel current polygon",
        "Completed seats: " + str(len(seats)),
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
        current_points.append((x, y))
        draw_annotations()

    elif event == cv2.EVENT_RBUTTONDOWN and current_points:
        current_points.pop()
        draw_annotations()


# --------------------------------------------------
# SEAT CREATION
# --------------------------------------------------

def create_seat():
    global current_name, current_id, current_points

    name = input("\nSeat name (e.g. Seat 01): ").strip()

    if not name:
        print("Seat name cannot be empty.")
        return False

    seat_id = name.lower().replace(" ", "_")

    existing_ids = {
        polygon["id"]
        for polygon in non_seat_polygons + seats
    }

    if seat_id in existing_ids:
        print(f"ID '{seat_id}' already exists.")
        return False

    current_name = name
    current_id = seat_id
    current_points = []

    print(f"\nDrawing {current_name}")
    print("Left click to add points.")
    print("Right click to undo.")
    print("Press ENTER to finish.")

    draw_annotations()

    while True:
        key = cv2.waitKey(20) & 0xFF

        if key in (13, 10):
            if len(current_points) < MIN_POLYGON_POINTS:
                print("A seat polygon requires at least 3 points.")
                continue

            coordinates = [
                list(point)
                for point in current_points
            ]

            seats.append({
                "id": current_id,
                "name": current_name,
                "type": "seat",
                "coordinates": coordinates,
            })

            print(f"Completed: {current_id}")

            current_points = []
            return True

        elif key == ord("r"):
            current_points.clear()
            draw_annotations()
            print("Current polygon reset.")

        elif key == ESC_KEY:
            current_points.clear()
            print("Current seat cancelled.")
            return False

        if cv2.getWindowProperty(
            WINDOW_NAME,
            cv2.WND_PROP_VISIBLE,
        ) < 1:
            current_points.clear()
            return False


# --------------------------------------------------
# MAIN
# --------------------------------------------------

def main():
    global seats

    print("\nOfficeSense Seat Annotation")
    print("---------------------------")

    print(f"Camera: {config['camera_id']}")
    print(f"Image: {width} x {height}")
    print(f"Existing zones/other polygons: {len(non_seat_polygons)}")
    print(f"Existing seats: {len(existing_seats)}")

    if existing_seats:
        choice = input(
            "\nKeep existing seats or replace them? [K/R]: "
        ).strip().lower()

        if choice == "k":
            seats = list(existing_seats)

        elif choice == "r":
            seats = []

        else:
            print("Invalid choice. Exiting without changes.")
            return

    cv2.namedWindow(
        WINDOW_NAME,
        cv2.WINDOW_AUTOSIZE,
    )

    cv2.setMouseCallback(
        WINDOW_NAME,
        mouse_callback,
    )

    draw_annotations()

    save_requested = False

    try:
        while True:
            print("\nOptions:")
            print("1. Add a seat")
            print("2. Save and exit")
            print("3. Cancel")

            choice = input("Choose an option: ").strip()

            if choice == "1":
                create_seat()
                draw_annotations()

            elif choice == "2":
                save_requested = True
                break

            elif choice == "3":
                print("Changes cancelled.")
                break

            else:
                print("Invalid option.")

    finally:
        cv2.destroyAllWindows()

    if save_requested:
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

        for seat in seats:
            print(f"- {seat['id']}")


if __name__ == "__main__":
    main()
