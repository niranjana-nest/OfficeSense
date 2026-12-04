
import os
import uuid
from datetime import datetime

from officesense.inference.registry import ModelRegistry
from officesense.ingestion.redis_stream import (
    acknowledge_frame,
    get_redis_client,
    read_frames,
)
from officesense.rules.crowding import CrowdingRule
from officesense.spatial.config_loader import load_camera_config
from officesense.spatial.seat_occupancy import SeatOccupancyTracker
from officesense.spatial.zone_mapper import map_detections_to_zones
from officesense.storage.database import (
    create_mongo_client,
    create_ttl_index,
    get_database,
    save_frame_result,
)


MODEL_PATH = os.getenv("MODEL_PATH", "yolo26n.pt")
CONFIDENCE = float(os.getenv("CONFIDENCE", "0.25"))
MAX_PEOPLE = int(os.getenv("MAX_PEOPLE", "6"))
MIN_DURATION_S = float(os.getenv("MIN_DURATION_S", "8"))
SEAT_DWELL_SECONDS = float(os.getenv("SEAT_DWELL_SECONDS", "3"))

SESSION_ID = os.getenv("SESSION_ID") or str(uuid.uuid4())
REDIS_STREAM = os.getenv(
    "REDIS_STREAM",
    f"officesense:frames:{SESSION_ID}",
)


def get_camera_resources(camera_id, registry, detectors, camera_configs):
    if camera_id not in detectors:
        detectors[camera_id] = registry.load(
            "person_detector",
            model_path=MODEL_PATH,
            confidence=CONFIDENCE,
        )

    if camera_id not in camera_configs:
        camera_configs[camera_id] = load_camera_config(camera_id)

    return detectors[camera_id], camera_configs[camera_id]


def process_frame(frame_data, detector, camera_config):
    frame = frame_data["frame"]

    detections = detector.track(frame, imgsz=640)

    frame_height, frame_width = frame.shape[:2]

    if (
        camera_config["image_width"] != frame_width
        or camera_config["image_height"] != frame_height
    ):
        raise ValueError(
            f"Video dimensions ({frame_width}x{frame_height}) do not "
            f"match camera configuration dimensions "
            f"({camera_config['image_width']}x"
            f"{camera_config['image_height']})."
        )

    detections = map_detections_to_zones(
        detections,
        camera_config["polygons"],
    )

    zone_counts = {}

    for detection in detections:
        for zone_id in detection["zone_ids"]:
            zone_counts[zone_id] = zone_counts.get(zone_id, 0) + 1

    return detections, len(detections), zone_counts


def build_frame_result(frame_data, detector, results):
    detections = results["detections"]
    people_count = results["people_count"]
    zone_counts = results["zone_counts"]
    seat_states = results["seat_states"]

    occupied_seats = sum(
        1 for state in seat_states.values() if state["occupied"]
    )

    return {
        "camera_id": frame_data["camera_id"],
        "session_id": frame_data["session_id"],
        "video_time_s": frame_data["video_time_s"],
        "ts": datetime.fromisoformat(frame_data["ts"]),
        "frame_no": frame_data["frame_no"],
        "models": {
            "person_detector": detector.model_name,
        },
        "people_count": people_count,
        "zone_counts": zone_counts,
        "seat_states": seat_states,
        "seat_summary": {
            "total_seats": len(seat_states),
            "occupied_seats": occupied_seats,
            "available_seats": len(seat_states) - occupied_seats,
        },
        "detections": detections,
    }


def store_crowding_event(db, event, session_id):
    if event is None:
        return False

    event["session_id"] = session_id
    db["events"].insert_one(event)

    print("Crowding event stored.")

    return True


def main():
    redis_client = get_redis_client()

    consumer_name = f"worker-{uuid.uuid4().hex[:8]}"

    print("Starting OfficeSense consumer")
    print(f"Session: {SESSION_ID}")
    print(f"Redis stream: {REDIS_STREAM}")
    print(f"Consumer: {consumer_name}")

    registry = ModelRegistry()

    detectors = {}
    camera_configs = {}
    seat_trackers = {}

    crowding_rule = CrowdingRule(
        max_people=MAX_PEOPLE,
        min_duration_s=MIN_DURATION_S,
    )

    mongo_client = create_mongo_client()
    db = get_database(mongo_client)

    create_ttl_index(db)

    processed = 0
    total_people = 0
    events_created = 0

    try:
        print("Waiting for video frames...")

        for message_id, frame_data in read_frames(
            redis_client,
            consumer_name,
            stream_name=REDIS_STREAM,
        ):

            # Stop when the producer signals that the video has ended.
            if frame_data["message_type"] == "end":
                acknowledge_frame(
                    redis_client,
                    message_id,
                    stream_name=REDIS_STREAM,
                )

                print("End-of-video signal received.")
                break

            camera_id = frame_data["camera_id"]
            session_id = frame_data["session_id"]

            detector, camera_config = get_camera_resources(
                camera_id,
                registry,
                detectors,
                camera_configs,
            )

            detections, people_count, zone_counts = process_frame(
                frame_data,
                detector,
                camera_config,
            )

            if camera_id not in seat_trackers:
                seat_trackers[camera_id] = SeatOccupancyTracker(
                    dwell_threshold_seconds=SEAT_DWELL_SECONDS,
                )

            seat_ids = [
                polygon["id"]
                for polygon in camera_config["polygons"]
                if polygon.get("type") == "seat"
            ]

            seat_states = seat_trackers[camera_id].update(
                detections=detections,
                timestamp=frame_data["video_time_s"],
                seat_ids=seat_ids,
            )

            event_ts = datetime.fromisoformat(frame_data["ts"])

            event = crowding_rule.evaluate(
                camera_id=camera_id,
                people_count=people_count,
                video_time_s=frame_data["video_time_s"],
                event_ts=event_ts,
            )

            results = {
                "detections": detections,
                "people_count": people_count,
                "zone_counts": zone_counts,
                "seat_states": seat_states,
            }

            frame_result = build_frame_result(
                frame_data,
                detector,
                results,
            )

            save_frame_result(db, frame_result)

            if store_crowding_event(db, event, session_id):
                events_created += 1

            acknowledge_frame(
                redis_client,
                message_id,
                stream_name=REDIS_STREAM,
            )

            processed += 1
            total_people += people_count

            print(
                f"Processed frame {frame_data['frame_no']} | "
                f"People: {people_count} | "
                f"Total processed: {processed}"
            )

    except KeyboardInterrupt:
        print("Consumer interrupted.")

    finally:
        redis_client.close()
        mongo_client.close()

        print("\nProcessing summary")
        print("------------------")
        print(f"Session: {SESSION_ID}")
        print(f"Frames processed: {processed}")
        print(f"Total people detections: {total_people}")
        print(f"Crowding events created: {events_created}")
        print("Consumer stopped.")


if __name__ == "__main__":
    main()

# import os
# import uuid
# from datetime import datetime

# from officesense.inference.registry import ModelRegistry
# from officesense.ingestion.redis_stream import (
#     acknowledge_frame,
#     get_redis_client,
#     read_frames,
# )
# from officesense.rules.crowding import CrowdingRule
# from officesense.spatial.config_loader import load_camera_config
# from officesense.spatial.seat_occupancy import SeatOccupancyTracker
# from officesense.spatial.zone_mapper import map_detections_to_zones
# from officesense.storage.database import (
#     create_mongo_client,
#     create_ttl_index,
#     get_database,
#     save_frame_result,
# )

# MODEL_PATH = os.getenv("MODEL_PATH", "yolo26n.pt")
# CONFIDENCE = float(os.getenv("CONFIDENCE", "0.25"))

# MAX_PEOPLE = int(os.getenv("MAX_PEOPLE", "6"))
# MIN_DURATION_S = float(os.getenv("MIN_DURATION_S", "8"))

# SEAT_DWELL_SECONDS = float(
#     os.getenv("SEAT_DWELL_SECONDS", "3")
# )


# def get_camera_resources(camera_id, registry, detectors, camera_configs):
#     """Get or initialize resources for a camera."""

#     if camera_id not in detectors:
#         detectors[camera_id] = registry.load(
#             "person_detector",
#             model_path=MODEL_PATH,
#             confidence=CONFIDENCE,
#         )

#     if camera_id not in camera_configs:
#         camera_configs[camera_id] = load_camera_config(camera_id)

#     return detectors[camera_id], camera_configs[camera_id]


# def process_frame(frame_data, detector, camera_config):
#     """Detect people, track them and assign them to zones and seats."""

#     frame = frame_data["frame"]

#     detections = detector.track(frame, imgsz=640)

#     frame_height, frame_width = frame.shape[:2]

#     if (
#         camera_config["image_width"] != frame_width
#         or camera_config["image_height"] != frame_height
#     ):
#         raise ValueError(
#             f"Frame dimensions ({frame_width}x{frame_height}) "
#             f"do not match camera configuration "
#             f"({camera_config['image_width']}x"
#             f"{camera_config['image_height']}) "
#             f"for camera {frame_data['camera_id']}"
#         )

#     detections = map_detections_to_zones(
#         detections,
#         camera_config["polygons"],
#     )

#     zone_counts = {}

#     for detection in detections:
#         for zone_id in detection["zone_ids"]:
#             zone_counts[zone_id] = zone_counts.get(zone_id, 0) + 1

#     return detections, len(detections), zone_counts


# def build_frame_result(frame_data, detector, results):
#     """Build the MongoDB document for a processed frame."""

#     detections = results["detections"]
#     people_count = results["people_count"]
#     zone_counts = results["zone_counts"]
#     seat_states = results["seat_states"]

#     occupied_seats = sum(
#         1 for state in seat_states.values()
#         if state["occupied"]
#     )

#     return {
#         "camera_id": frame_data["camera_id"],
#         "session_id": frame_data["session_id"],
#         "video_time_s": frame_data["video_time_s"],
#         "ts": datetime.fromisoformat(frame_data["ts"]),
#         "frame_no": frame_data["frame_no"],
#         "models": {
#             "person_detector": detector.model_name,
#         },
#         "people_count": people_count,
#         "zone_counts": zone_counts,
#         "seat_states": seat_states,
#         "seat_summary": {
#             "total_seats": len(seat_states),
#             "occupied_seats": occupied_seats,
#             "available_seats": len(seat_states) - occupied_seats,
#         },
#         "detections": detections,
#     }


# def store_crowding_event(db, event):
#     """Store and report a crowding event."""

#     if event is None:
#         return False

#     db["events"].insert_one(event)

#     print("\n*** CROWDING EVENT CREATED ***")
#     print(f"Camera: {event['camera_id']}")
#     print(f"People: {event['details']['count']}")
#     print(f"Duration: {event['details']['duration_s']} seconds")
#     print("Stored in MongoDB events collection.\n")

#     return True


# def create_session_id():
#     """Generate a unique ID for one consumer session."""
#     return str(uuid.uuid4())


# def main(): # noqa: PLR0915
#     redis_client = get_redis_client()

#     session_id = str(uuid.uuid4())
#     consumer_name = f"worker-{uuid.uuid4().hex[:8]}"

#     print(f"Session ID: {session_id}")

#     registry = ModelRegistry()
#     detectors = {}
#     camera_configs = {}
#     seat_trackers = {}

#     crowding_rule = CrowdingRule(
#         max_people=MAX_PEOPLE,
#         min_duration_s=MIN_DURATION_S,
#     )

#     mongo_client = create_mongo_client()
#     db = get_database(mongo_client)

#     create_ttl_index(db)

#     processed = 0
#     total_people = 0
#     events_created = 0

#     print(f"Consumer started: {consumer_name}")
#     print(f"Model: {MODEL_PATH}")
#     print(f"Confidence: {CONFIDENCE}")
#     print(f"Crowding limit: {MAX_PEOPLE}")
#     print(f"Crowding duration: {MIN_DURATION_S}s")
#     print(f"Seat dwell threshold: {SEAT_DWELL_SECONDS}s")
#     print("Waiting for Redis messages...\n")

#     try:
#         for message_id, frame_data in read_frames(
#             redis_client, consumer_name
#         ):
#             camera_id = frame_data["camera_id"]
#             frame_data["session_id"] = session_id

#             detector, camera_config = get_camera_resources(
#                 camera_id,
#                 registry,
#                 detectors,
#                 camera_configs,
#             )

#             detections, people_count, zone_counts = process_frame(
#                 frame_data,
#                 detector,
#                 camera_config,
#             )

#             if camera_id not in seat_trackers:
#                 seat_trackers[camera_id] = SeatOccupancyTracker(
#                     dwell_threshold_seconds=SEAT_DWELL_SECONDS
#                 )

#             seat_ids = [
#                 polygon["id"]
#                 for polygon in camera_config["polygons"]
#                 if polygon.get("type") == "seat"
#             ]

#             seat_states = seat_trackers[camera_id].update(
#                 detections=detections,
#                 timestamp=frame_data["video_time_s"],
#                 seat_ids=seat_ids,
#             )

#             event_ts = datetime.fromisoformat(frame_data["ts"])

#             event = crowding_rule.evaluate(
#                 camera_id=camera_id,
#                 people_count=people_count,
#                 video_time_s=frame_data["video_time_s"],
#                 event_ts=event_ts,
#             )

#             frame_result = build_frame_result(
#                 frame_data,
#                 detector,
#                 {
#                     "detections": detections,
#                     "people_count": people_count,
#                     "zone_counts": zone_counts,
#                     "seat_states": seat_states,
#                 },
#             )

#             save_frame_result(db, frame_result)

#             if store_crowding_event(db, event):
#                 events_created += 1

#             acknowledge_frame(redis_client, message_id)

#             processed += 1
#             total_people += people_count

#             occupied_seats = sum(
#                 1 for state in seat_states.values()
#                 if state["occupied"]
#             )

#             print(
#                 f"Frame {frame_data['frame_no']} | "
#                 f"Video time: {frame_data['video_time_s']:.1f}s | "
#                 f"People: {people_count} | "
#                 f"Occupied seats: {occupied_seats}/{len(seat_ids)} | "
#                 f"Stored in MongoDB"
#             )

#     except KeyboardInterrupt:
#         print("\nConsumer stopped.")

#     finally:
#         redis_client.close()
#         mongo_client.close()

#         print(f"\nFrames processed: {processed}")
#         print(f"Total detections: {total_people}")
#         print(f"Crowding events created: {events_created}")


# if __name__ == "__main__":
#     main()
