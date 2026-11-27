from shapely.geometry import Point, Polygon

MIN_POLYGON_POINTS = 3


def point_in_polygon(point, polygon_coordinates):
    if len(polygon_coordinates) < MIN_POLYGON_POINTS:
        raise ValueError("A polygon must have at least 3 vertices.")

    polygon = Polygon(polygon_coordinates)

    if not polygon.is_valid:
        raise ValueError("Invalid polygon geometry.")

    return polygon.covers(Point(point))


def get_detection_position(detection):
    if "bbox" not in detection:
        raise ValueError("Detection must contain a bbox.")

    x1, y1, x2, y2 = detection["bbox"]

    if x2 < x1 or y2 < y1:
        raise ValueError("Invalid bounding box coordinates.")

    x = (x1 + x2) / 2
    y = y2

    return (x, y)


def map_detections_to_zones(detections, polygons):
    mapped_detections = []

    zones = [
        polygon
        for polygon in polygons
        if polygon.get("type", "zone") != "seat"
    ]

    seats = [
        polygon
        for polygon in polygons
        if polygon.get("type", "zone")== "seat"
    ]

    for detection in detections:
        position = get_detection_position(detection)

        matched_zones = []
        matched_seats = []

        for zone in zones:
            if point_in_polygon(
                position,
                zone["coordinates"],
            ):
                matched_zones.append(zone["id"])

        for seat in seats:
            if point_in_polygon(
                position,
                seat["coordinates"],
            ):
                matched_seats.append(seat["id"])

        mapped_detection = detection.copy()

        mapped_detection["position"] = position
        mapped_detection["zone_ids"] = matched_zones
        mapped_detection["seat_ids"] = matched_seats

        mapped_detections.append(mapped_detection)

    return mapped_detections
