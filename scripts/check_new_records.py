from officesense.storage.database import create_mongo_client, get_database

client = create_mongo_client()
db = get_database(client)

collection = db["frame_results"]

print("Records with session_id:",
      collection.count_documents({"session_id": {"$exists": True}}))

print("\nLatest record:")
print(collection.find_one(
    {"session_id": {"$exists": True}},
    {
        "_id": 0,
        "camera_id": 1,
        "session_id": 1,
        "video_time_s": 1,
        "frame_no": 1,
        "people_count": 1,
    },
    sort=[("ts", -1)]
))

client.close()