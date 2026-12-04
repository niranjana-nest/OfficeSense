
from officesense.analytics.aggregator import aggregate_people_counts

sample_data = [
    {
        "camera_id": "test-camera-01",
        "session_id": "session-A",
        "video_time_s": 1,
        "people_count": 3,
    },
    {
        "camera_id": "test-camera-01",
        "session_id": "session-A",
        "video_time_s": 3,
        "people_count": 5,
    },
    {
        "camera_id": "test-camera-01",
        "session_id": "session-A",
        "video_time_s": 7,
        "people_count": 4,
    },
    {
        "camera_id": "test-camera-01",
        "session_id": "session-A",
        "video_time_s": 12,
        "people_count": 6,
    },
    {
        "camera_id": "test-camera-01",
        "session_id": "session-B",
        "video_time_s": 1,
        "people_count": 8,
    },
]

result = aggregate_people_counts(sample_data)

print(result.to_string(index=False))
