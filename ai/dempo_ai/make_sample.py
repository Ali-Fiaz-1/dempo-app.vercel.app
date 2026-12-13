"""Create a dummy test clip from the sample images that ship with Ultralytics.

Real office clips (with consent) replace this when the client supplies them (Section 7.2).
Run: python -m dempo_ai.make_sample
"""

from pathlib import Path

import cv2
import numpy as np

from dempo_ai.config import settings

WIDTH, HEIGHT, FPS = 1280, 720, 10


def _pan(image: np.ndarray, seconds: float) -> list[np.ndarray]:
    """Slow zoom-and-pan across a still image so the clip looks like a moving camera."""
    h, w = image.shape[:2]
    frames = []
    count = int(seconds * FPS)
    for i in range(count):
        t = i / max(1, count - 1)
        scale = 1.0 - 0.15 * t
        cw, ch = int(w * scale), int(h * scale)
        x = int((w - cw) * t)
        y = int((h - ch) * 0.5)
        crop = image[y:y + ch, x:x + cw]
        frames.append(cv2.resize(crop, (WIDTH, HEIGHT), interpolation=cv2.INTER_AREA))
    return frames


def make_sample(output: Path | None = None, seconds_per_image: float = 6.0) -> Path:
    from ultralytics.utils import ASSETS

    output = output or settings.samples_dir / "sample_office.mp4"
    output.parent.mkdir(parents=True, exist_ok=True)
    images = [cv2.imread(str(path)) for path in sorted(Path(ASSETS).glob("*.jpg"))]
    images = [img for img in images if img is not None]
    if not images:
        raise RuntimeError("No sample images found in the Ultralytics package.")

    writer = cv2.VideoWriter(str(output), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (WIDTH, HEIGHT))
    try:
        for image in images:
            for frame in _pan(image, seconds_per_image):
                writer.write(frame)
    finally:
        writer.release()
    return output


if __name__ == "__main__":
    path = make_sample()
    print(f"Sample clip written: {path}")
