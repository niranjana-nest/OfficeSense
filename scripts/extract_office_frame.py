
import argparse
from pathlib import Path

import cv2


def extract_frame(video_path, output_path):
    video_path = Path(video_path)
    output_path = Path(output_path)

    cap = cv2.VideoCapture(str(video_path))

    if not cap.isOpened():
        raise RuntimeError(f"Could not open video: {video_path}")

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    middle_frame = total_frames // 2

    cap.set(cv2.CAP_PROP_POS_FRAMES, middle_frame)

    success, frame = cap.read()
    cap.release()

    if not success:
        raise RuntimeError(f"Could not extract frame from {video_path}")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    if not cv2.imwrite(str(output_path), frame):
        raise RuntimeError(f"Could not save image: {output_path}")

    height, width = frame.shape[:2]

    print(f"\nVideo: {video_path.name}")
    print(f"Extracted frame: {output_path}")
    print(f"Resolution: {width} x {height}")


def main():
    parser = argparse.ArgumentParser(
        description="Extract a representative frame from a video."
    )

    parser.add_argument("--video", required=True)
    parser.add_argument("--output", required=True)

    args = parser.parse_args()

    extract_frame(args.video, args.output)


if __name__ == "__main__":
    main()
