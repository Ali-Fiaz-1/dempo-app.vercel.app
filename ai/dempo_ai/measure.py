"""AI accuracy measurement against labelled clips (Requirements Section 7.2; Part 3.5 is round 1).

    python -m dempo_ai.measure                                  # samples/labels.csv, report in output/measurement.md
    python -m dempo_ai.measure --labels samples/office.csv --round 2
    python -m dempo_ai.measure --sweep                          # also try other limits and show the best ones

Labels file (CSV, one row per labelled stretch of a clip, times in seconds):

    file,start,end,posture,activity,zone,note
    office_01.mp4,0,120,good,working,,
    office_01.mp4,120,240,bad,idle,0.1 0.2 0.6 0.9,two people: score the one in this box

- `end` empty = to the end of the clip. Long stretches are cut into minutes (`--minute`, 60 s); each minute is one
  comparison, as Section 7.2 asks. A stretch shorter than a minute counts once.
- `posture`: good / bad, or `-` to leave it out. `activity`: working / idle, or `-`. Idle covers Idle and Inactive.
- `zone` (optional): the seat as fractions of the frame `x1 y1 x2 y2`; the biggest person whose centre is inside it is
  scored. Without a zone, the biggest person in the frame.

What is compared:
- Person detection: frames in which the labelled person was found / all frames of labelled stretches (target 95 %).
- Posture: the minute's posture against the label. An Uncertain minute is reported apart and not counted (POST-05).
- Activity: whether the minute had movement above the limit (Working) or not (Idle) against the label. The state rule
  (Idle after 3 still minutes in a row) is fixed logic on top of that and is tested in the unit tests.
Targets: 80 % agreement for posture and for activity.

The pose model runs once per clip; the keypoints are cached in output/measure_cache, so a sweep takes seconds.
No frame is stored.
"""

import argparse
import csv
import itertools
import json
import sys
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from dempo_ai.activity import ActivityThresholds, is_moving
from dempo_ai.config import settings
from dempo_ai.keypoints import Keypoint, PersonPose
from dempo_ai.minute import MinuteSettings, SeatMonitor
from dempo_ai.posture import PostureThresholds, classify

T0 = datetime(2026, 1, 1, tzinfo=UTC)
DETECTION_TARGET, AGREEMENT_TARGET = 0.95, 0.80


@dataclass(frozen=True)
class Label:
    file: str
    start: float
    end: float | None
    posture: str | None
    activity: str | None
    zone: tuple[float, float, float, float] | None = None
    note: str = ""


@dataclass(frozen=True)
class Limits:
    posture: PostureThresholds = PostureThresholds()
    activity: ActivityThresholds = ActivityThresholds()
    minute: MinuteSettings = MinuteSettings()


@dataclass
class Row:
    """One compared minute."""

    file: str
    start: float
    end: float
    posture_label: str | None
    activity_label: str | None
    posture: str
    activity: str  # working / idle (movement), or absent
    frames: int
    found: int
    reasons: list[str] = field(default_factory=list)


def _choice(value: str, allowed: tuple[str, ...]) -> str | None:
    value = (value or "").strip().lower()
    if value in ("", "-"):
        return None
    if value not in allowed:
        raise ValueError(f"'{value}' should be one of {', '.join(allowed)} or -")
    return value


def load_labels(path: Path) -> list[Label]:
    labels = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        for line, row in enumerate(csv.DictReader(f), start=2):
            try:
                zone = tuple(float(v) for v in row["zone"].split()) if (row.get("zone") or "").strip() else None
                if zone is not None and len(zone) != 4:
                    raise ValueError("zone needs four numbers: x1 y1 x2 y2")
                labels.append(Label(
                    file=row["file"].strip(), start=float(row.get("start") or 0),
                    end=float(row["end"]) if (row.get("end") or "").strip() else None,
                    posture=_choice(row.get("posture", ""), ("good", "bad")),
                    activity=_choice(row.get("activity", ""), ("working", "idle")),
                    zone=zone, note=(row.get("note") or "").strip(),
                ))
            except (KeyError, ValueError) as error:
                raise SystemExit(f"{path}, line {line}: {error}") from error
    return labels


# ---------------------------------------------------------------------- poses (model run once, then cached)

def _to_json(people: list[PersonPose]) -> list:
    return [[list(p.box), p.confidence, [[k.x, k.y, k.confidence] for k in p.keypoints]] for p in people]


def _from_json(data: list) -> list[PersonPose]:
    return [PersonPose(box=tuple(b), confidence=c, keypoints=[Keypoint(*k) for k in kps]) for b, c, kps in data]


def clip_poses(path: Path, interval: float, cache_dir: Path, detector=None) -> tuple[list[tuple[float, list[PersonPose]]], tuple[int, int]]:
    """Every person in every analysed frame of the clip, with the frame size. Cached by file size and time."""
    stat = path.stat()
    cache = cache_dir / f"{path.stem}_{interval:g}s.json"
    key = [stat.st_size, int(stat.st_mtime), interval, settings.pose_image_size]
    if cache.exists():
        saved = json.loads(cache.read_text(encoding="utf-8"))
        if saved.get("key") == key:
            return [(t, _from_json(p)) for t, p in saved["frames"]], tuple(saved["size"])
    from dempo_ai.camera import VideoCamera
    from dempo_ai.pose import PoseEstimator

    detector = detector or PoseEstimator()
    frames, size = [], (0, 0)
    for frame in VideoCamera(str(path), frame_interval=interval, loop=False).frames():
        size = (frame.image.shape[1], frame.image.shape[0])
        frames.append((frame.timestamp, detector.detect(frame.image)))
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"key": key, "size": size, "frames": [(t, _to_json(p)) for t, p in frames]}), encoding="utf-8")
    return frames, size


def seat_person(people: list[PersonPose], zone: tuple[float, float, float, float] | None, size: tuple[int, int]) -> PersonPose | None:
    if zone is not None:
        x1, y1, x2, y2 = zone[0] * size[0], zone[1] * size[1], zone[2] * size[0], zone[3] * size[1]
        people = [p for p in people if x1 <= p.center[0] <= x2 and y1 <= p.center[1] <= y2]
    if not people:
        return None
    return max(people, key=lambda p: (p.box[2] - p.box[0]) * (p.box[3] - p.box[1]))


# ---------------------------------------------------------------------- comparison

def _stretches(label: Label, clip_end: float, minute: float) -> list[tuple[float, float]]:
    end = min(label.end, clip_end) if label.end is not None else clip_end
    if end - label.start <= minute:
        return [(label.start, end)]
    cuts, at = [], label.start
    while end - at >= minute / 2:
        cuts.append((at, min(at + minute, end)))
        at += minute
    return cuts


def compare(labels: list[Label], clips: dict[str, tuple[list, tuple[int, int]]], limits: Limits, minute: float = 60) -> list[Row]:
    rows = []
    for label in labels:
        frames, size = clips[label.file]
        clip_end = frames[-1][0] + (frames[1][0] - frames[0][0] if len(frames) > 1 else 1) if frames else 0
        for start, end in _stretches(label, clip_end, minute):
            monitor = SeatMonitor(
                "measure", None, thresholds=limits.activity, settings=replace(limits.minute, minute_seconds=10**9, min_frames=1),
                min_keypoint_confidence=limits.activity.min_keypoint_confidence,
            )
            count = found = 0
            for t, people in frames:
                if not start <= t < end:
                    continue
                person = seat_person(people, label.zone, size)
                count += 1
                found += person is not None
                monitor.observe(T0 + timedelta(seconds=t), person, classify(person, limits.posture) if person else None)
            [event] = monitor.flush() or [None]
            if event is None:
                continue
            if event.activity == "absent":
                activity = "absent"
            else:
                activity = {True: "working", False: "idle", None: "uncertain"}[is_moving(monitor.last_mean_motion, limits.activity)]
            rows.append(Row(label.file, start, end, label.posture, label.activity, event.posture, activity, count, found, event.reasons))
    return rows


@dataclass
class Summary:
    frames: int
    found: int
    posture_scored: int
    posture_agree: int
    posture_uncertain: int
    activity_scored: int
    activity_agree: int

    @staticmethod
    def of(rows: list[Row]) -> "Summary":
        posture = [r for r in rows if r.posture_label]
        activity = [r for r in rows if r.activity_label]
        decided = [r for r in posture if r.posture != "uncertain"]
        return Summary(
            frames=sum(r.frames for r in rows), found=sum(r.found for r in rows),
            posture_scored=len(decided), posture_agree=sum(r.posture == r.posture_label for r in decided),
            posture_uncertain=len(posture) - len(decided),
            activity_scored=len(activity), activity_agree=sum(r.activity == r.activity_label for r in activity),
        )

    @staticmethod
    def pct(part: int, whole: int) -> float | None:
        return part / whole if whole else None

    @property
    def detection(self) -> float | None:
        return self.pct(self.found, self.frames)

    @property
    def posture(self) -> float | None:
        return self.pct(self.posture_agree, self.posture_scored)

    @property
    def activity(self) -> float | None:
        return self.pct(self.activity_agree, self.activity_scored)


# ---------------------------------------------------------------------- sweep

POSTURE_GRID = {"max_neck_deg": (20, 25, 30, 35, 40), "max_torso_lean_deg": (15, 20, 25, 30), "max_shoulder_tilt_deg": (8, 10, 12, 15)}
MOTION_GRID = (0.01, 0.015, 0.02, 0.03, 0.04, 0.05)


def sweep(labels, clips, base: Limits, minute: float) -> tuple[list, list]:
    posture = []
    for values in itertools.product(*POSTURE_GRID.values()):
        limits = replace(base, posture=replace(base.posture, **dict(zip(POSTURE_GRID, values, strict=True))))
        s = Summary.of(compare(labels, clips, limits, minute))
        posture.append((s.posture or 0, -s.posture_uncertain, dict(zip(POSTURE_GRID, values, strict=True)), s))
    motion = []
    for value in MOTION_GRID:
        limits = replace(base, activity=replace(base.activity, working_motion=value))
        s = Summary.of(compare(labels, clips, limits, minute))
        motion.append((s.activity or 0, 0, {"working_motion": value}, s))
    return sorted(posture, key=lambda x: x[:2], reverse=True)[:5], sorted(motion, key=lambda x: x[:2], reverse=True)


# ---------------------------------------------------------------------- report

def _p(value: float | None) -> str:
    return "–" if value is None else f"{value * 100:.0f} %"


def _mark(value: float | None, target: float) -> str:
    return "" if value is None else (" (target met)" if value >= target else " (below target)")


def report(rows: list[Row], limits: Limits, round_no: int, labels_path: Path, sweeps: tuple[list, list] | None) -> str:
    s = Summary.of(rows)
    p, a = limits.posture, limits.activity
    detection = f"{_p(s.detection)} ({s.found} of {s.frames}){_mark(s.detection, DETECTION_TARGET)}"
    posture = f"{_p(s.posture)} ({s.posture_agree} of {s.posture_scored}){_mark(s.posture, AGREEMENT_TARGET)}"
    activity = f"{_p(s.activity)} ({s.activity_agree} of {s.activity_scored}){_mark(s.activity, AGREEMENT_TARGET)}"
    lines = [
        f"# AI measurement, round {round_no}",
        "",
        f"Labels: `{labels_path.name}` · {len({r.file for r in rows})} clips · {len(rows)} compared stretches · "
        f"made {datetime.now().strftime('%d %b %Y %H:%M')}",
        "",
        "| Measure | Result | Target |",
        "|---|---|---|",
        f"| Person found in labelled frames | {detection} | 95 % |",
        f"| Posture agrees with label | {posture} | 80 % |",
        f"| Posture Uncertain (not counted, POST-05) | {s.posture_uncertain} | – |",
        f"| Activity agrees with label | {activity} | 80 % |",
        "",
        f"Limits used: neck {p.max_neck_deg:.0f}°, torso lean {p.max_torso_lean_deg:.0f}°, "
        f"shoulder tilt {p.max_shoulder_tilt_deg:.0f}°, bad minute ≥ {limits.minute.bad_posture_ratio * 100:.0f} % of confident frames, "
        f"movement limit {a.working_motion:g} shoulder widths per frame, present ≥ {a.absent_present_ratio * 100:.0f} % of frames.",
        "",
        "| Clip | Seconds | Posture label → result | Activity label → result | Person found | Reasons |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows:
        def cell(label, got):
            if not label:
                return f"– → {got}"
            return f"{label} → {got}" + (" ✓" if label == got else (" (not counted)" if got == "uncertain" else " ✗"))
        lines.append(f"| {r.file} | {r.start:g}–{r.end:g} | {cell(r.posture_label, r.posture)} | "
                     f"{cell(r.activity_label, r.activity)} | {r.found}/{r.frames} | {', '.join(r.reasons) or '–'} |")
    if sweeps:
        best_posture, motion = sweeps
        lines += ["", "## Other limits tried (sweep)", "", "Posture, best five:", "", "| Limits | Agreement | Uncertain |", "|---|---|---|"]
        lines += [f"| {', '.join(f'{k} {v}' for k, v in vals.items())} | {_p(sm.posture)} ({sm.posture_agree}/{sm.posture_scored}) | "
                  f"{sm.posture_uncertain} |" for _, _, vals, sm in best_posture]
        lines += ["", "Movement limit:", "", "| working_motion | Agreement |", "|---|---|"]
        lines += [f"| {vals['working_motion']} | {_p(sm.activity)} ({sm.activity_agree}/{sm.activity_scored}) |"
                  for _, _, vals, sm in motion]
        lines += ["", "A sweep on few clips can overfit; change a default only when the better value also makes sense on the picture."]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure AI accuracy against labelled clips (Section 7.2)")
    parser.add_argument("--labels", type=Path, default=settings.samples_dir / "labels.csv")
    parser.add_argument("--clips", type=Path, default=None, help="folder of the clips (default: the labels file's folder)")
    parser.add_argument("--interval", type=float, default=settings.frame_interval_seconds)
    parser.add_argument("--minute", type=float, default=60, help="seconds per compared stretch")
    parser.add_argument("--round", type=int, default=1, dest="round_no")
    parser.add_argument("--sweep", action="store_true")
    parser.add_argument("--out", type=Path, default=settings.output_dir / "measurement.md")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")  # the Windows console cannot show every symbol of the report

    labels = load_labels(args.labels)
    folder = args.clips or args.labels.parent
    clips = {}
    for name in sorted({lb.file for lb in labels}):
        print(f"Reading {name} ...", flush=True)
        clips[name] = clip_poses(folder / name, args.interval, settings.output_dir / "measure_cache")
    limits = Limits(
        posture=PostureThresholds(
            min_person_confidence=settings.min_person_confidence, min_keypoint_confidence=settings.min_keypoint_confidence,
        ),
        activity=ActivityThresholds(absent_present_ratio=settings.absent_present_ratio, working_motion=settings.working_motion),
        minute=MinuteSettings(bad_posture_ratio=settings.bad_posture_ratio),
    )
    rows = compare(labels, clips, limits, args.minute)
    text = report(rows, limits, args.round_no, args.labels, sweep(labels, clips, limits, args.minute) if args.sweep else None)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8")
    print(text)
    print(f"Saved {args.out}")


if __name__ == "__main__":
    main()
