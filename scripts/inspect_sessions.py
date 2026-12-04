from officesense.storage.database import create_mongo_client, get_database

SESSION_GAP_SECONDS = 60

client = create_mongo_client()
db = get_database(client)

records = list(
    db["frame_results"]
    .find(
        {"camera_id": "test-camera-01"},
        {"_id": 0, "ts": 1, "frame_no": 1, "people_count": 1}
    )
    .sort("ts", 1)
)

if not records:
    print("No records found.")
else:
    sessions = []
    current_session = [records[0]]

    for record in records[1:]:
        previous = current_session[-1]

        gap = (record["ts"] - previous["ts"]).total_seconds()

        # A gap greater than 60 seconds indicates a possible new run.
        if gap > SESSION_GAP_SECONDS:
            sessions.append(current_session)
            current_session = []

        current_session.append(record)

    sessions.append(current_session)

    print(f"Total sessions detected: {len(sessions)}\n")

    for index, session in enumerate(sessions, start=1):
        print(f"Session {index}")
        print(f"  Frames: {len(session)}")
        print(f"  First frame: {session[0]['frame_no']}")
        print(f"  Last frame: {session[-1]['frame_no']}")
        print(f"  Started: {session[0]['ts']}")
        print(f"  Ended: {session[-1]['ts']}")
        print(
            f"  People count range: "
            f"{min(r['people_count'] for r in session)} - "
            f"{max(r['people_count'] for r in session)}"
        )
        print()

client.close()