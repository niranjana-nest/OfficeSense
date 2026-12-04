
import pandas as pd


def aggregate_people_counts(frame_results, interval_seconds=5):
    """
    Aggregate people counts by camera, replay session and video time.

    Returns average, peak, minimum people counts and
    number of processed frames per interval.
    """

    if not frame_results:
        return pd.DataFrame()

    df = pd.DataFrame(frame_results)

    required_columns = [
        "camera_id",
        "session_id",
        "video_time_s",
        "people_count",
    ]

    if not all(column in df.columns for column in required_columns):
        raise ValueError("Frame results are missing required fields.")

    df["video_time_s"] = pd.to_numeric(
        df["video_time_s"], errors="coerce"
    )
    df["people_count"] = pd.to_numeric(
        df["people_count"], errors="coerce"
    )

    df = df.dropna(subset=required_columns)

    if df.empty:
        return pd.DataFrame()

    # Assign each frame to a 5-second video-time interval.
    df["interval_start_s"] = (
        df["video_time_s"] // interval_seconds
    ) * interval_seconds

    # Aggregate separately for each camera and replay session.
    aggregated = (
        df.groupby(
            ["camera_id", "session_id", "interval_start_s"]
        )["people_count"]
        .agg(["mean", "max", "min", "count"])
        .reset_index()
    )

    aggregated = aggregated.rename(
        columns={
            "mean": "average_people",
            "max": "peak_people",
            "min": "minimum_people",
            "count": "frames_processed",
        }
    )

    aggregated["average_people"] = (
        aggregated["average_people"].round(2)
    )

    return aggregated
