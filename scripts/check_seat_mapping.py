
from officesense.spatial.config_loader import load_camera_config
from officesense.spatial.zone_mapper import map_detections_to_zones


def main():
    camera_id = "test-camera-01"
    config = load_camera_config(camera_id)

    # Get all seat and zone polygons from the camera config.
    polygons = config["polygons"]

    # Test detections: bbox format is [x1, y1, x2, y2].
    detections = [
        {
            "track_id": 1,
            "class": "person",
            "bbox": [280, 250, 320, 350],
        },
        {
            "track_id": 2,
            "class": "person",
            "bbox": [50, 200, 100, 300],
        },
        {
            "track_id": 3,
            "class": "person",
            "bbox": [700, 350, 740, 420],
        },
    ]

    results = map_detections_to_zones(detections, polygons)

    for detection in results:
        print(f"\nTrack ID: {detection['track_id']}")
        print(f"Position: {detection['position']}")
        print(f"Zones: {detection['zone_ids']}")
        print(f"Seats: {detection['seat_ids']}")

    print("\nSeat mapping test completed!")


if __name__ == "__main__":
    main()
