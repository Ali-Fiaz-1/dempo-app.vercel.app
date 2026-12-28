"""YOLOv8-Pose wrapper: people (AI-01) and 17 body keypoints (AI-02) for each frame."""

import numpy as np

from dempo_ai.config import settings
from dempo_ai.keypoints import Keypoint, PersonPose


class PoseEstimator:
    def __init__(self, model_path: str | None = None, detection_confidence: float = 0.25, image_size: int | None = None):
        from ultralytics import YOLO  # imported here so the rest of the package works without torch

        self.model = YOLO(model_path or settings.pose_model)
        self.detection_confidence = detection_confidence
        # The picture is scaled to this many pixels before the model looks at it. Bigger finds small, far people but is slower.
        self.image_size = image_size or settings.pose_image_size

    def detect(self, image: np.ndarray) -> list[PersonPose]:
        result = self.model.predict(image, conf=self.detection_confidence, imgsz=self.image_size, classes=[0], verbose=False)[0]
        if result.boxes is None or result.keypoints is None or len(result.boxes) == 0:
            return []
        boxes = result.boxes.xyxy.cpu().numpy()
        scores = result.boxes.conf.cpu().numpy()
        points = result.keypoints.data.cpu().numpy()  # shape (people, 17, 3): x, y, confidence
        people = []
        for box, score, kps in zip(boxes, scores, points, strict=False):
            keypoints = [Keypoint(float(p[0]), float(p[1]), float(p[2]) if len(p) > 2 else 1.0) for p in kps]
            people.append(PersonPose(box=tuple(float(v) for v in box), confidence=float(score), keypoints=keypoints))
        # Left-to-right order keeps person numbers stable between frames for the demo.
        return sorted(people, key=lambda p: p.center[0])
