"""Skeleton overlay for the live view and demo videos (POST-02)."""

import cv2
import numpy as np

from dempo_ai.keypoints import INDEX, SKELETON, PersonPose
from dempo_ai.posture import Posture, PostureResult

# BGR colours
COLORS = {
    Posture.GOOD: (166, 195, 34),  # teal
    Posture.BAD: (82, 68, 240),  # red
    Posture.UNCERTAIN: (192, 163, 148),  # grey
}


def draw_person(image: np.ndarray, person: PersonPose, result: PostureResult, label: str, min_conf: float = 0.5) -> None:
    color = COLORS[result.posture]
    x1, y1, x2, y2 = (int(v) for v in person.box)
    cv2.rectangle(image, (x1, y1), (x2, y2), color, 2)

    for a, b in SKELETON:
        pa, pb = person.keypoints[INDEX[a]], person.keypoints[INDEX[b]]
        if pa.confidence >= min_conf and pb.confidence >= min_conf:
            cv2.line(image, (int(pa.x), int(pa.y)), (int(pb.x), int(pb.y)), (255, 255, 255), 2, cv2.LINE_AA)
    for point in person.keypoints:
        if point.confidence >= min_conf:
            cv2.circle(image, (int(point.x), int(point.y)), 4, color, -1, cv2.LINE_AA)

    text = f"{label}: {result.posture.value.upper()}"
    if result.reasons and result.posture == Posture.BAD:
        text += f" ({result.reasons[0]})"
    (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 1)
    top = max(0, y1 - th - 10)
    cv2.rectangle(image, (x1, top), (x1 + tw + 10, top + th + 10), color, -1)
    cv2.putText(image, text, (x1 + 5, top + th + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)


def draw_header(image: np.ndarray, text: str) -> None:
    cv2.rectangle(image, (0, 0), (image.shape[1], 34), (32, 17, 11), -1)
    cv2.putText(image, text, (12, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (247, 237, 232), 1, cv2.LINE_AA)
