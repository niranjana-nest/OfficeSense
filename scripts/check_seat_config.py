
from pathlib import Path

from shapely.geometry import Polygon

from officesense.spatial.config_loader import load_camera_config


def main():
    camera_id = "test-camera-01"

    config = load_camera_config(camera_id)

    seats = [
        polygon
        for polygon in config["polygons"]
        if polygon.get("type") == "seat"
    ]

    print(f"Camera: {camera_id}")
    print(f"Total seats: {len(seats)}")

    for seat in seats:
        polygon = Polygon(seat["coordinates"])

        print(f"\nSeat: {seat['id']}")
        print(f"Valid: {polygon.is_valid}")
        print(f"Area: {polygon.area:.2f} pixels")

        if polygon.is_empty or not polygon.is_valid:
            raise ValueError(
                f"Invalid seat polygon: {seat['id']}"
            )

    print("\nAll seat polygons are valid!")


if __name__ == "__main__":
    main()
