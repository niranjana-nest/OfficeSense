import cv2

video_path = "data/videos/office_desks_video.mp4"
output_path = "assets/test_images/office_desks_frame.jpg"

cap = cv2.VideoCapture(video_path)

if not cap.isOpened():
    raise RuntimeError(f"Could not open video: {video_path}")

# Extract a frame from the middle of the video.
total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
middle_frame = total_frames // 2

cap.set(cv2.CAP_PROP_POS_FRAMES, middle_frame)

success, frame = cap.read()

if not success:
    raise RuntimeError("Could not extract video frame.")

cv2.imwrite(output_path, frame)
cap.release()

print(f"Frame extracted: {output_path}")
print(f"Frame dimensions: {frame.shape[1]} x {frame.shape[0]}")
