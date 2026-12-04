
import json
from pathlib import Path

import cv2
import numpy as np

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

MIN_POLYGON_POINTS = 3
ESC_KEY = 27

IMAGE_PATH = "assets/test_images/office_video2_frame.jpg"
CONFIG_PATH = Path("configs/zones/test-camera-02.json")

WINDOW_NAME = "OfficeSense Polygon Annotation"

MAX_DISPLAY_WIDTH = 1100
MAX_DISPLAY_HEIGHT = 700

image = cv2.imread(IMAGE_PATH)

if image is None:
    raise FileNotFoundError(f"Could not load image: {IMAGE_PATH}")

height, width = image.shape[:2]

# Scale image for display while preserving original coordinates.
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

if CONFIG_PATH.exists():
    with CONFIG_PATH.open("r", encoding="utf-8") as file:
        config = json.load(file)

    if (
        config["image_width"] != width
        or config["image_height"] != height
    ):
        raise ValueError(
            "Annotation image dimensions do not match camera configuration."
        )

    existing_polygons = config.get("polygons", [])

else:
    config = {
        "camera_id": "office-video-2",
        "image_width": width,
        "image_height": height,
        "polygons": [],
    }
    existing_polygons = []


# --------------------------------------------------
# STATE
# --------------------------------------------------

polygons = []
current_points = []

current_name = ""
current_type = ""


# --------------------------------------------------
# VISUALIZATION
# --------------------------------------------------

def get_polygon_color(polygon_type):
    colors = {
        "zone": (0, 200, 0),
        "seat": (255, 150, 0),
        "meeting_room": (255, 0, 255),
        "restricted_area": (0, 0, 255),
    }

    return colors.get(polygon_type, (255, 255, 0))


def draw_annotations():
    display = display_image.copy()

    # Draw all completed polygons.
    for polygon in polygons:
        points = np.array(
            polygon["coordinates"],
            dtype=np.float32,
        )

        points = (points * scale).astype(np.int32)

        color = get_polygon_color(polygon["type"])

        cv2.polylines(
            display,
            [points],
            isClosed=True,
            color=color,
            thickness=2,
        )

        cv2.putText(
            display,
            f"{polygon['name']} ({polygon['type']})",
            tuple(points[0]),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.4,
            color,
            1,
        )

    # Draw the polygon currently being created.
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
        points = np.array(
            current_points,
            dtype=np.float32,
        )

        points = (points * scale).astype(np.int32)

        cv2.polylines(
            display,
            [points],
            isClosed=False,
            color=(0, 0, 255),
            thickness=2,
        )

    instructions = [
        f"Drawing: {current_name} [{current_type}]",
        "LEFT CLICK: Add point",
        "RIGHT CLICK: Undo last point",
        "ENTER: Finish polygon",
        "R: Reset current polygon",
        "S: Save all polygons",
        "ESC: Cancel without saving",
        f"Completed polygons: {len(polygons)}",
    ]

    y_position = 20

    for instruction in instructions:
        # Dark outline for readability.
        cv2.putText(
            display,
            instruction,
            (10, y_position),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            (0, 0, 0),
            3,
        )

        # White text.
        cv2.putText(
            display,
            instruction,
            (10, y_position),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            (255, 255, 255),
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
# POLYGON CREATION
# --------------------------------------------------

def create_polygon():
    global current_name, current_type, current_points

    name = input("\nPolygon name: ").strip()

    if not name:
        print("Name cannot be empty.")
        return False

    polygon_type = input(
        "Polygon type (zone/seat/meeting_room/etc.): "
    ).strip().lower()

    if not polygon_type:
        print("Type cannot be empty.")
        return False

    existing_ids = {
        polygon["id"]
        for polygon in polygons
    }

    polygon_id = name.strip().lower().replace(" ", "_")

    if polygon_id in existing_ids:
        print(f"Polygon ID '{polygon_id}' already exists.")
        return False

    current_name = name
    current_type = polygon_type
    current_points = []

    print(f"\nDrawing {current_name} ({current_type})")
    print("Left click to add points.")
    print("Right click to undo.")
    print("Press ENTER to finish.")

    draw_annotations()

    while True:
        key = cv2.waitKey(20) & 0xFF

        if key in (13, 10):
            if len(current_points) < MIN_POLYGON_POINTS:
                print("A polygon requires at least 3 points.")
                continue

            coordinates = [
                list(point)
                for point in current_points
            ]

            polygons.append({
                "id": polygon_id,
                "name": current_name,
                "type": polygon_type,
                "coordinates": coordinates,
            })

            print(f"Completed: {polygon_id}")

            current_points = []
            return True

        elif key == ord("r"):
            current_points.clear()
            draw_annotations()
            print("Current polygon reset.")

        elif key == ESC_KEY:
            current_points.clear()
            print("Current polygon cancelled.")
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
    global polygons

    print("\nOfficeSense Generic Polygon Annotation")
    print("--------------------------------------")

    print(f"Camera: {config['camera_id']}")
    print(f"Image: {width} x {height}")
    print(f"Existing polygons: {len(existing_polygons)}")

    if existing_polygons:
        choice = input(
            "\nKeep existing polygons or replace them? "
            "[K/R]: "
        ).strip().lower()

        if choice == "r":
            polygons = []

        elif choice == "k":
            polygons = list(existing_polygons)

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

    while True:
        print("\nOptions:")
        print("1. Add a polygon")
        print("2. Save and exit")
        print("3. Cancel")

        choice = input("Choose an option: ").strip()

        if choice == "1":
            create_polygon()
            draw_annotations()

        elif choice == "2":
            save_requested = True
            break

        elif choice == "3":
            print("Changes cancelled.")
            break

        else:
            print("Invalid option.")

    cv2.destroyAllWindows()

    if save_requested:
        config["polygons"] = polygons

        CONFIG_PATH.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        with CONFIG_PATH.open("w", encoding="utf-8") as file:
            json.dump(config, file, indent=4)

        print("\nConfiguration saved successfully!")
        print(f"Total polygons: {len(polygons)}")

        for polygon in polygons:
            print(
                f"- {polygon['id']} "
                f"({polygon['type']})"
            )


if __name__ == "__main__":
    main()
