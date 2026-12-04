from officesense.storage.database import create_mongo_client, get_database

client = create_mongo_client()
db = get_database(client)

collection = db["frame_results"]

print("Total frame records:", collection.count_documents({}))

print("\nEarliest record:")
print(collection.find_one({}, {"_id": 0}, sort=[("ts", 1)]))

print("\nLatest record:")
print(collection.find_one({}, {"_id": 0}, sort=[("ts", -1)]))

print("\nRecords per camera:")
for item in collection.aggregate([
    {"$group": {"_id": "$camera_id", "count": {"$sum": 1}}},
]):
    print(item)

client.close()