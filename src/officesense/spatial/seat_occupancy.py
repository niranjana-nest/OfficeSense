class SeatOccupancyTracker:
    def __init__(self, dwell_threshold_seconds=3, grace_period_seconds=2):
        self.dwell_threshold = dwell_threshold_seconds
        self.grace_period = grace_period_seconds
        self.seat_states = {}

    def update(self, detections, timestamp, seat_ids):
        """
        Update seat occupancy using tracked person detections.

        timestamp: frame timestamp in seconds.
        seat_ids: list of configured seat IDs.
        """
        observed_seats = {}

        # Find which tracked person is currently detected in each seat.
        for detection in detections:
            track_id = detection.get("track_id")

            if track_id is None:
                continue

            for seat_id in detection.get("seat_ids", []):
                if seat_id not in observed_seats:
                    observed_seats[seat_id] = track_id

        results = {}

        for seat_id in seat_ids:
            track_id = observed_seats.get(seat_id)
            state = self.seat_states.get(seat_id)

            if track_id is not None:
                # Start a new occupancy candidate if the tracked person changed.
                if state is None or state["track_id"] != track_id:
                    state = {
                        "track_id": track_id,
                        "first_seen": timestamp,
                        "last_seen": timestamp,
                    }
                    self.seat_states[seat_id] = state
                else:
                    state["last_seen"] = timestamp

            if state is None:
                results[seat_id] = {
                    "occupied": False,
                    "track_id": None,
                    "dwell_seconds": 0,
                }
                continue

            dwell = timestamp - state["first_seen"]
            recently_seen = (
                timestamp - state["last_seen"]
                <= self.grace_period
            )

            occupied = (
                dwell >= self.dwell_threshold
                and recently_seen
            )

            results[seat_id] = {
                "occupied": occupied,
                "track_id": state["track_id"] if occupied else None,
                "dwell_seconds": round(dwell, 2),
            }

            # Remove stale candidates after the grace period.
            if not recently_seen:
                del self.seat_states[seat_id]

                results[seat_id] = {
                    "occupied": False,
                    "track_id": None,
                    "dwell_seconds": 0,
                }

        return results
