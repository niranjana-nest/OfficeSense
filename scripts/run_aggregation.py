from officesense.storage.database import create_mongo_client, get_database
from officesense.analytics.aggregator import aggregate_people_counts


client = create_mongo_client()
db = get_database(client)

try:
    collection = db["frame_results"]

    # Find the most recently processed replay.
    latest_record = collection.find_one(
        {"session_id": {"$exists": True}},
        {"_id": 0, "session_id": 1, "camera_id": 1},
        sort=[("ts", -1)],
    )

    if not latest_record:
        print("No session-aware records found.")
    else:
        session_id = latest_record["session_id"]
        camera_id = latest_record["camera_id"]

        # Fetch only frames belonging to this replay.
        frame_results = list(
            collection.find(
                {
                    "session_id": session_id,
                    "camera_id": camera_id,
                },
                {"_id": 0},
            ).sort("video_time_s", 1)
        )

        print(f"Session: {session_id}")
        print(f"Frames retrieved: {len(frame_results)}")

        # Aggregate the real frame results.
        aggregated = aggregate_people_counts(frame_results)

        print("\nAggregated people counts:")
        print(aggregated.to_string(index=False))

finally:
    client.close()
