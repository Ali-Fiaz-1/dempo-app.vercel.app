"""YOLOv8-Pose wrapper: people (AI-01) and 17 body keypoints (AI-02) for each frame."""

import numpy as np

from dempo_ai.config import settings
from dempo_ai.keypoints import Keypoint, PersonPose

# A person at least this tall (share of the picture height) is "near": their body points are better at the small picture size.
NEAR_PERSON_HEIGHT = 0.4
NEAR_IMAGE_SIZE = 640


def _overlap(a: tuple, b: tuple) -> float:
    """Shared area of two boxes divided by the area they cover together (0 to 1)."""
    width, height = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    if width <= 0 or height <= 0:
        return 0.0
    shared = width * height
    return shared / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - shared)


def merge_sizes(large: list[PersonPose], small: list[PersonPose], frame_height: int) -> list[PersonPose]:
    """`large` = people from the big picture (finds far people), `small` = from the small one. Near people come from `small`."""
    near = [p for p in small if p.box[3] - p.box[1] >= NEAR_PERSON_HEIGHT * frame_height]
    far = [p for p in large if all(_overlap(p.box, n.box) < 0.5 for n in near)]
    return near + far


class PoseEstimator:
    def __init__(self, model_path: str | None = None, detection_confidence: float = 0.25, image_size: int | None = None):
        from ultralytics import YOLO  # imported here so the rest of the package works without torch

        self.model = YOLO(model_path or settings.pose_model)
        self.detection_confidence = detection_confidence
        # The picture is scaled to this many pixels before the model looks at it. Bigger finds small, far people but is slower.
        self.image_size = image_size or settings.pose_image_size

    def detect(self, image: np.ndarray) -> list[PersonPose]:
        people = self._predict(image, self.image_size)
        if self.image_size > NEAR_IMAGE_SIZE:
            people = merge_sizes(people, self._predict(image, NEAR_IMAGE_SIZE), image.shape[0])
        # Left-to-right order keeps person numbers stable between frames for the demo.
        return sorted(people, key=lambda p: p.center[0])

    def _predict(self, image: np.ndarray, size: int) -> list[PersonPose]:
        result = self.model.predict(image, conf=self.detection_confidence, imgsz=size, classes=[0], verbose=False)[0]
        if result.boxes is None or result.keypoints is None or len(result.boxes) == 0:
            return []
        boxes = result.boxes.xyxy.cpu().numpy()
        scores = result.boxes.conf.cpu().numpy()
        points = result.keypoints.data.cpu().numpy()  # shape (people, 17, 3): x, y, confidence
        people = []
        for box, score, kps in zip(boxes, scores, points, strict=False):
            keypoints = [Keypoint(float(p[0]), float(p[1]), float(p[2]) if len(p) > 2 else 1.0) for p in kps]
            people.append(PersonPose(box=tuple(float(v) for v in box), confidence=float(score), keypoints=keypoints))
        return people
