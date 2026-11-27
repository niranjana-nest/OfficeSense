
from officesense.spatial.seat_occupancy import SeatOccupancyTracker


def test_seat_becomes_occupied_after_dwell_threshold():
    tracker = SeatOccupancyTracker(dwell_threshold_seconds=3)

    seats = ["seat_01"]
    detections = [
        {"track_id": 1, "seat_ids": ["seat_01"]}
    ]

    result = tracker.update(detections, 0, seats)
    assert result["seat_01"]["occupied"] is False

    result = tracker.update(detections, 2, seats)
    assert result["seat_01"]["occupied"] is False

    result = tracker.update(detections, 3, seats)
    assert result["seat_01"]["occupied"] is True


def test_seat_remains_occupied_during_short_detection_gap():
    tracker = SeatOccupancyTracker(
        dwell_threshold_seconds=3,
        grace_period_seconds=2,
    )

    seats = ["seat_01"]
    detection = [{"track_id": 1, "seat_ids": ["seat_01"]}]

    tracker.update(detection, 0, seats)
    tracker.update(detection, 3, seats)

    result = tracker.update([], 4, seats)

    assert result["seat_01"]["occupied"] is True


def test_seat_becomes_unoccupied_after_detection_gap():
    tracker = SeatOccupancyTracker(
        dwell_threshold_seconds=3,
        grace_period_seconds=2,
    )

    seats = ["seat_01"]
    detection = [{"track_id": 1, "seat_ids": ["seat_01"]}]

    tracker.update(detection, 0, seats)
    tracker.update(detection, 3, seats)

    result = tracker.update([], 6, seats)

    assert result["seat_01"]["occupied"] is False
