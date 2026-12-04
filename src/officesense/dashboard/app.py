
import os
import subprocess
import tempfile
import uuid
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv
from pymongo import MongoClient

from officesense.analytics.aggregator import aggregate_people_counts


# ---------------------------------------------------------
# PROJECT CONFIGURATION
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")

MONGODB_URI = os.getenv("MONGODB_URI")

VIDEOS = {
    "Office Desks": {
        "path": "data/videos/office_desks_video.mp4",
        "camera_id": "test-camera-01",
    },
    "Office Video 2": {
        "path": "data/videos/office_video2.mp4",
        "camera_id": "test-camera-02",
    },
}


st.set_page_config(
    page_title="OfficeSense Analytics",
    page_icon="🏢",
    layout="wide",
)


# ---------------------------------------------------------
# DATABASE
# ---------------------------------------------------------

@st.cache_resource
def get_database():
    """Connect to MongoDB and return OfficeSense database."""
    if not MONGODB_URI:
        raise ValueError("MONGODB_URI is missing from .env")

    client = MongoClient(
        MONGODB_URI,
        serverSelectionTimeoutMS=5000,
    )

    client.admin.command("ping")

    return client["officesense"]


@st.cache_data(ttl=10)
def load_data():
    """Fetch frame results and events from MongoDB."""
    db = get_database()

    frames = list(
        db["frame_results"].find(
            {},
            {"_id": 0},
        ).sort("ts", 1)
    )

    events = list(
        db["events"].find(
            {},
            {"_id": 0},
        ).sort("started", -1).limit(100)
    )

    return frames, events


# ---------------------------------------------------------
# VIDEO PROCESSING
# ---------------------------------------------------------

def run_processing(video_name):
    """
    Start Redis, launch the consumer, run the producer,
    and wait for the consumer to finish processing.
    """

    video = VIDEOS[video_name]

    session_id = str(uuid.uuid4())
    redis_stream = f"officesense:frames:{session_id}"

    st.write(f"**Video:** {video_name}")
    st.write(f"**Camera:** {video['camera_id']}")
    st.write(f"**Session:** `{session_id[:8]}`")

    base_command = ["docker", "compose"]

    # Start Redis.
    redis_result = subprocess.run(
        base_command + ["up", "-d", "redis"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
    )

    if redis_result.returncode != 0:
        raise RuntimeError(
            "Could not start Redis:\n" + redis_result.stderr
        )

    # Environment variables shared by both containers.
    shared_environment = [
        "-e", f"SESSION_ID={session_id}",
        "-e", f"REDIS_STREAM={redis_stream}",
    ]

    consumer_command = (
        base_command
        + [
            "run",
            "--rm",
            "--no-deps",
        ]
        + shared_environment
        + ["consumer"]
    )

    producer_command = (
        base_command
        + [
            "run",
            "--rm",
            "--no-deps",
            "-e", f"VIDEO_PATH={video['path']}",
            "-e", f"CAMERA_ID={video['camera_id']}",
            "-e", "FRAME_STRIDE=25",
        ]
        + shared_environment
        + ["producer"]
    )

    # Start consumer first so it is ready to receive frames.
    with tempfile.TemporaryFile(mode="w+t") as consumer_log:
        consumer_process = subprocess.Popen(
            consumer_command,
            cwd=PROJECT_ROOT,
            stdout=consumer_log,
            stderr=subprocess.STDOUT,
            text=True,
        )

        try:
            # Run producer and wait for the video to finish publishing.
            producer_result = subprocess.run(
                producer_command,
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
            )

            if producer_result.returncode != 0:
                raise RuntimeError(
                    "Producer failed:\n" + producer_result.stderr
                )

            # Consumer exits after receiving the end-of-video marker.
            consumer_return_code = consumer_process.wait(timeout=900)

            consumer_log.seek(0)
            consumer_output = consumer_log.read()

            if consumer_return_code != 0:
                raise RuntimeError(
                    "Consumer failed:\n" + consumer_output
                )

        except Exception:
            if consumer_process.poll() is None:
                consumer_process.terminate()

                try:
                    consumer_process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    consumer_process.kill()
                    consumer_process.wait()

            raise

    return {
        "session_id": session_id,
        "producer_output": producer_result.stdout,
        "consumer_output": consumer_output,
    }


# ---------------------------------------------------------
# HEADER AND VIDEO PROCESSING CONTROLS
# ---------------------------------------------------------

with st.container(border=True):

    st.title("🏢 OfficeSense")
    st.caption("AI Video Analytics for Office Spaces")

    st.info(
        "Recorded-video replay analytics | "
        "Select an office video and process it through "
        "the OfficeSense AI pipeline."
    )

    st.subheader("Video Processing")

    selected_video_name = st.selectbox(
        "Select office video",
        list(VIDEOS.keys()),
    )

    selected_video_info = VIDEOS[selected_video_name]

    st.caption(
        f"Camera ID: {selected_video_info['camera_id']} | "
        f"Video: {selected_video_info['path']}"
    )

    if st.button(
        "▶ Process Video",
        type="primary",
        use_container_width=True,
    ):

        try:
            with st.spinner(
                "Processing video... Please wait while "
                "OfficeSense analyses the frames."
            ):
                job_result = run_processing(selected_video_name)

            st.session_state["last_job_success"] = True
            st.session_state["last_job_result"] = job_result

            st.cache_data.clear()

            st.success(
                f"{selected_video_name} processed successfully!"
            )

        except Exception as error:
            st.session_state["last_job_success"] = False
            st.session_state["last_job_error"] = str(error)

    # Display the most recent processing result.
    if st.session_state.get("last_job_success"):

        result = st.session_state["last_job_result"]

        with st.expander("Latest processing logs"):
            st.markdown("**Producer output**")
            st.code(result["producer_output"] or "No output")

            st.markdown("**Consumer output**")
            st.code(result["consumer_output"] or "No output")

    elif st.session_state.get("last_job_success") is False:

        st.error(
            st.session_state.get(
                "last_job_error",
                "An unknown processing error occurred.",
            )
        )

    st.divider()

    if st.button("Refresh dashboard"):
        st.cache_data.clear()
        st.rerun()


# ---------------------------------------------------------
# LOAD ANALYTICS DATA
# ---------------------------------------------------------

try:
    frames, events = load_data()

except Exception as error:
    st.error(f"Could not connect to MongoDB: {error}")
    st.stop()


if not frames:
    st.warning(
        "No frame results found. Select a video above and "
        "click Process Video to start."
    )
    st.stop()


df = pd.DataFrame(frames)

df["ts"] = pd.to_datetime(df["ts"], utc=True)


# ---------------------------------------------------------
# CAMERA AND SESSION SELECTION
# ---------------------------------------------------------

cameras = sorted(df["camera_id"].dropna().unique())

selected_camera = st.selectbox(
    "Select camera",
    cameras,
)

df = df[df["camera_id"] == selected_camera].copy()

df = df.dropna(subset=["session_id"])

if df.empty:
    st.warning("No session-aware records available.")
    st.stop()


sessions = (
    df.groupby("session_id")["ts"]
    .max()
    .sort_values(ascending=False)
    .index.tolist()
)

selected_session = st.selectbox(
    "Select replay session",
    sessions,
    format_func=lambda session: session[:8],
)

df = df[df["session_id"] == selected_session].copy()

if df.empty:
    st.warning("No data available for this session.")
    st.stop()


# ---------------------------------------------------------
# LATEST FRAME METRICS
# ---------------------------------------------------------

latest = df.iloc[-1]

people = int(latest.get("people_count", 0))

seat_summary = latest.get("seat_summary", {}) or {}

occupied = int(seat_summary.get("occupied_seats", 0))
total_seats = int(seat_summary.get("total_seats", 0))
available = int(seat_summary.get("available_seats", 0))


# ---------------------------------------------------------
# OCCUPANCY OVERVIEW
# ---------------------------------------------------------

with st.container(border=True):

    st.subheader("Occupancy Overview")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("People detected", people)
    col2.metric("Occupied seats", occupied)
    col3.metric("Available seats", available)
    col4.metric("Total processed frames", len(df))

    st.caption(
        f"Latest processed timestamp: "
        f"{latest['ts'].strftime('%Y-%m-%d %H:%M:%S UTC')}"
    )


# ---------------------------------------------------------
# PEOPLE DETECTION TREND
# ---------------------------------------------------------

with st.container(border=True):

    st.subheader("People Detection Over Time")

    aggregated_df = aggregate_people_counts(
        df.to_dict("records"),
        interval_seconds=5,
    )

    if not aggregated_df.empty:

        aggregated_df["interval"] = (
            aggregated_df["interval_start_s"].astype(int).astype(str)
            + "–"
            + (
                aggregated_df["interval_start_s"] + 5
            ).astype(int).astype(str)
            + "s"
        )

        fig = px.line(
            aggregated_df,
            x="interval",
            y=["average_people", "peak_people"],
            markers=True,
            title=(
                "Average and peak people detected "
                "per 5-second interval"
            ),
            labels={
                "interval": "Video elapsed time",
                "value": "People detected",
                "variable": "Metric",
            },
        )

        st.plotly_chart(fig, width="stretch")

    else:
        st.info("No aggregated people-count data available.")


# ---------------------------------------------------------
# ZONE OCCUPANCY
# ---------------------------------------------------------

with st.container(border=True):

    st.subheader("Zone Occupancy")

    zone_rows = []

    for _, row in df.iterrows():

        for zone, count in (
            row.get("zone_counts", {}) or {}
        ).items():

            zone_rows.append({
                "Timestamp": row["ts"],
                "Zone": zone,
                "People": count,
            })

    if zone_rows:

        zone_df = pd.DataFrame(zone_rows)

        zone_fig = px.line(
            zone_df,
            x="Timestamp",
            y="People",
            color="Zone",
            markers=True,
            title="People detected per zone",
        )

        st.plotly_chart(zone_fig, width="stretch")

    else:
        st.info("No zone occupancy data available.")


# ---------------------------------------------------------
# SEAT UTILISATION
# ---------------------------------------------------------

with st.container(border=True):

    st.subheader("Seat Utilisation")

    seat_states = latest.get("seat_states", {}) or {}

    if seat_states:

        seat_rows = []

        for seat_id, state in seat_states.items():

            seat_rows.append({
                "Seat": seat_id,
                "Status": (
                    "Occupied"
                    if state.get("occupied")
                    else "Available"
                ),
                "Dwell (seconds)": state.get(
                    "dwell_seconds",
                    0,
                ),
            })

        seat_df = pd.DataFrame(seat_rows)

        st.dataframe(
            seat_df,
            width="stretch",
            hide_index=True,
        )

        occupied_count = sum(
            1
            for state in seat_states.values()
            if state.get("occupied")
        )

        if total_seats:

            utilisation = occupied_count / total_seats * 100

            st.metric(
                "Current seat utilisation",
                f"{utilisation:.1f}%",
            )

    else:
        st.info("No seat state data available.")


# ---------------------------------------------------------
# CROWDING EVENTS
# ---------------------------------------------------------

with st.container(border=True):

    st.subheader("Recent Crowding Events")

    camera_events = [
        event
        for event in events
        if (
            event.get("camera_id") == selected_camera
            and event.get("session_id") == selected_session
        )
    ]

    if camera_events:

        event_rows = []

        for event in camera_events:

            details = event.get("details", {}) or {}

            event_rows.append({
                "Rule": event.get("rule_id", "Unknown"),
                "Severity": event.get("severity", "Unknown"),
                "Camera": event.get("camera_id", "Unknown"),
                "People": details.get("count", "—"),
                "Duration (seconds)": details.get(
                    "duration_s",
                    "—",
                ),
                "Started": event.get("started", "—"),
            })

        st.dataframe(
            pd.DataFrame(event_rows),
            width="stretch",
            hide_index=True,
        )

    else:
        st.info(
            "No crowding events recorded for this session."
        )


# ---------------------------------------------------------
# RAW FRAME RESULTS
# ---------------------------------------------------------

with st.container(border=True):

    with st.expander("Inspect processed frame records"):

        st.dataframe(
            df[
                [
                    column
                    for column in [
                        "ts",
                        "frame_no",
                        "people_count",
                        "zone_counts",
                        "seat_summary",
                    ]
                    if column in df.columns
                ]
            ],
            width="stretch",
            hide_index=True,
        )

    st.divider()

    st.caption(
        "OfficeSense | Analytics generated from "
        "recorded-video processing results."
    )
