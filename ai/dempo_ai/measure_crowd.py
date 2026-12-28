"""Accuracy on one busy office picture with many people (AI measurement round 3).

    python -m dempo_ai.measure_crowd                      # samples/round3/labels.csv, sizes 640 960 1280
    python -m dempo_ai.measure_crowd --sizes 640

The labels file has one row per person a human can see: the second of the clip, the position of the head in pixels, and
the posture (good / bad, or `-` when a human cannot say for sure). A person counts as found when the AI has a person
whose head is close to that point (one AI person per label). AI persons without a label are counted as extra.
Pictures with the AI's drawing are written to output/round3 (test material only; the service never stores frames).
"""

import argparse
import csv
import json
import math
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import cv2

from dempo_ai.config import settings
from dempo_ai.draw import COLORS
from dempo_ai.keypoints import PersonPose
from dempo_ai.posture import Posture, PostureThresholds, classify

HEAD = ("nose", "left_eye", "right_eye", "left_ear", "right_ear")
MAX_HEAD_DISTANCE = 32  # pixels in a 1280 x 720 picture, a bit more than one head


def head_point(person: PersonPose) -> tuple[float, float]:
    seen = [p for p in (person.point(n) for n in HEAD) if p.confidence >= 0.3]
    if seen:
        return sum(p.x for p in seen) / len(seen), sum(p.y for p in seen) / len(seen)
    x1, y1, x2, y2 = person.box
    return (x1 + x2) / 2, y1 + 0.15 * (y2 - y1)


def match(labels: list[dict], people: list[PersonPose], limit: float = MAX_HEAD_DISTANCE) -> dict[int, int]:
    """label number -> person number, nearest heads first, each used once."""
    pairs = sorted(
        (math.dist((lb["x"], lb["y"]), head_point(p)), i, j) for i, lb in enumerate(labels) for j, p in enumerate(people)
    )
    found: dict[int, int] = {}
    for distance, i, j in pairs:
        if distance <= limit and i not in found and j not in found.values():
            found[i] = j
    return found


def load(path: Path) -> dict[tuple[str, float], list[dict]]:
    groups = defaultdict(list)
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            groups[(row["file"], float(row["second"]))].append(
                {"x": float(row["head_x"]), "y": float(row["head_y"]), "posture": row["posture"], "note": row["note"]}
            )
    return groups


def read_frame(path: Path, second: float):
    video = cv2.VideoCapture(str(path))
    video.set(cv2.CAP_PROP_POS_MSEC, second * 1000)
    ok, image = video.read()
    video.release()
    if not ok:
        raise SystemExit(f"Cannot read second {second:g} of {path}")
    return image


def draw(image, labels, people, results, found):
    """Box colour = the AI's posture; orange circle = a person the AI missed."""
    for person, result in zip(people, results, strict=True):
        x1, y1, x2, y2 = (int(v) for v in person.box)
        cv2.rectangle(image, (x1, y1), (x2, y2), COLORS[result.posture], 2)
        cv2.putText(image, result.posture.value, (x1 + 2, max(12, y1 - 5)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(image, result.posture.value, (x1 + 2, max(12, y1 - 5)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
    for i, lb in enumerate(labels):
        if i not in found:
            cv2.circle(image, (int(lb["x"]), int(lb["y"])), 24, (0, 140, 255), 3, cv2.LINE_AA)
    return image


def main() -> None:
    parser = argparse.ArgumentParser(description="AI accuracy on a busy office picture")
    parser.add_argument("--labels", type=Path, default=settings.samples_dir / "round3" / "labels.csv")
    parser.add_argument("--sizes", type=int, nargs="+", default=[640, 960, 1280])
    parser.add_argument("--out", type=Path, default=settings.output_dir / "round3")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    from dempo_ai.pose import PoseEstimator

    args.out.mkdir(parents=True, exist_ok=True)
    groups, estimator = load(args.labels), PoseEstimator()
    limits = PostureThresholds(
        min_person_confidence=settings.min_person_confidence, min_keypoint_confidence=settings.min_keypoint_confidence,
    )
    everything = {}
    for size in args.sizes:
        estimator.image_size = size
        total, details = Counter(), []
        for (file, second), labels in groups.items():
            image = read_frame(args.labels.parent / file, second)
            estimator.detect(image)  # warm up, so the time below is honest
            started = time.perf_counter()
            people = estimator.detect(image)
            total["ms"] += (time.perf_counter() - started) * 1000
            results = [classify(p, limits) for p in people]
            found = match(labels, people)
            total["labels"] += len(labels)
            total["found"] += len(found)
            total["extra"] += len(people) - len(found)
            for i, lb in enumerate(labels):
                got = results[found[i]] if i in found else None
                details.append({"second": second, "note": lb["note"], "label": lb["posture"], "ai": got.posture.value if got else "missed",
                                "reasons": got.reasons if got else []})
                if lb["posture"] == "-":
                    continue
                total["clear"] += 1
                if got is None:
                    total["clear_missed"] += 1
                elif got.posture is Posture.UNCERTAIN:
                    total["clear_uncertain"] += 1
                else:
                    total["decided"] += 1
                    total["agree"] += got.posture.value == lb["posture"]
            cv2.imwrite(str(args.out / f"t{second:g}_{size}.jpg"), draw(image, labels, people, results, found))
        everything[size] = {"total": dict(total), "details": details}
        t = total
        print(f"size {size}: found {t['found']}/{t['labels']} ({100 * t['found'] / t['labels']:.0f} %), extra {t['extra']}, "
              f"posture right {t['agree']}/{t['decided']} decided (+{t['clear_uncertain']} uncertain, {t['clear_missed']} missed "
              f"of {t['clear']} clear), {t['ms'] / len(groups):.0f} ms per picture")
    (args.out / "result.json").write_text(json.dumps(everything, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
