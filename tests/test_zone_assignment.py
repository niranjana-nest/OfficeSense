
from officesense.spatial.zone_mapper import map_detections_to_zones


def test_detection_inside_zone():
    detections = [
        {"bbox": [100, 100, 150, 200], "conf": 0.95, "track_id": 1}
    ]

    zones = [
        {
            "id": "office",
            "coordinates": [
                [0, 0], [300, 0], [300, 300], [0, 300]
            ],
        }
    ]

    result = map_detections_to_zones(detections, zones)

    assert result[0]["zone_ids"] == ["office"]
    assert result[0]["track_id"] == 1


def test_detection_outside_zone():
    detections = [
        {"bbox": [400, 400, 450, 500], "conf": 0.90}
    ]

    zones = [
        {
            "id": "office",
            "coordinates": [
                [0, 0], [300, 0], [300, 300], [0, 300]
            ],
        }
    ]

    result = map_detections_to_zones(detections, zones)

    assert result[0]["zone_ids"] == []


def test_detection_can_match_multiple_zones():
    detections = [
        {"bbox": [100, 100, 150, 200], "conf": 0.95}
    ]

    zones = [
        {
            "id": "office",
            "coordinates": [
                [0, 0], [300, 0], [300, 300], [0, 300]
            ],
        },
        {
            "id": "work_area",
            "coordinates": [
                [50, 50], [200, 50], [200, 250], [50, 250]
            ],
        },
    ]

    result = map_detections_to_zones(detections, zones)

    assert result[0]["zone_ids"] == ["office", "work_area"]
