
from ultralytics import YOLO


class PersonDetector:
    """YOLO plug-in for person detection and tracking."""

    def __init__(self, model_path="yolo26n.pt", confidence=0.25):
        self.model = YOLO(model_path)
        self.confidence = confidence
        self.model_name = "yolo26n"

    def process(self, frame):
        """Run person detection and return structured detections."""

        results = self.model.predict(
            source=frame,
            conf=self.confidence,
            classes=[0],
            verbose=False
        )

        return self._extract_detections(results)

    def track(self, frame, imgsz=640):
        """Run person detection with persistent ByteTrack tracking."""

        results = self.model.track(
            source=frame,
            persist=True,
            tracker="bytetrack.yaml",
            conf=self.confidence,
            classes=[0],
            imgsz=imgsz,
            verbose=False
        )

        return self._extract_detections(results, include_track_id=True)

    @staticmethod
    def _extract_detections(results, include_track_id=False):
        """Convert YOLO results into structured detection dictionaries."""

        detections = []

        for result in results:
            if result.boxes is None:
                continue

            for box in result.boxes:
                coordinates = box.xyxy[0].tolist()

                detection = {
                    "bbox": [int(value) for value in coordinates],
                    "conf": round(float(box.conf[0]), 4)
                }

                if include_track_id and box.id is not None:
                    detection["track_id"] = int(box.id[0])

                detections.append(detection)

        return detections
