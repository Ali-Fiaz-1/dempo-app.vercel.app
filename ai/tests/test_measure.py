"""The measurement tool on hand-made poses (no model, no video)."""

import pytest

from dempo_ai.measure import Label, Limits, Summary, _stretches, compare, load_labels, report, seat_person
from tests.helpers import LEANING, UPRIGHT, person


def test_labels_file_is_read_and_checked(tmp_path):
    path = tmp_path / "labels.csv"
    path.write_text("file,start,end,posture,activity,zone,note\n"
                    "a.mp4,0,120,Good,working,,\n"
                    "b.mp4,5,,-,idle,0.1 0.2 0.5 0.9,two people\n", encoding="utf-8")
    a, b = load_labels(path)
    assert (a.posture, a.activity, a.end, a.zone) == ("good", "working", 120, None)
    assert (b.posture, b.end, b.zone, b.note) == (None, None, (0.1, 0.2, 0.5, 0.9), "two people")
    path.write_text("file,start,end,posture,activity\na.mp4,0,,slouched,working\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="line 2"):
        load_labels(path)


def test_long_stretches_are_cut_into_minutes():
    label = Label("a.mp4", 0, None, "good", None)
    assert _stretches(label, 10, 60) == [(0, 10)]
    assert _stretches(label, 150, 60) == [(0, 60), (60, 120), (120, 150)]
    assert _stretches(label, 140, 60) == [(0, 60), (60, 120)]  # a leftover under half a minute is dropped


def test_the_zone_picks_the_person_and_otherwise_the_biggest():
    small, big = person(at=(0, 0)), person(at=(400, 0), box=(300, 0, 700, 400))
    assert seat_person([small, big], None, (800, 400)) is big
    assert seat_person([small, big], (0, 0, 0.3, 1), (800, 400)) is small
    assert seat_person([small, big], (0.9, 0, 1, 1), (800, 400)) is None


def frames(make, n=20):
    return [(float(i), [make(i)] if make(i) else []) for i in range(n)]


def test_agreement_is_counted_and_uncertain_is_left_out():
    clips = {
        "good.mp4": (frames(lambda i: person(UPRIGHT, at=(8 if i % 2 else 0, 0))), (400, 400)),
        "bad.mp4": (frames(lambda i: person(LEANING)), (400, 400)),
        "far.mp4": (frames(lambda i: person(UPRIGHT, confidence=0.3, at=(8 if i % 2 else 0, 0))), (400, 400)),
    }
    labels = [Label("good.mp4", 0, None, "good", "working"), Label("bad.mp4", 0, None, "bad", "working"),
              Label("far.mp4", 0, None, "good", None)]
    rows = compare(labels, clips, Limits())
    assert [(r.posture, r.activity) for r in rows] == [("good", "working"), ("bad", "idle"), ("uncertain", "working")]
    s = Summary.of(rows)
    assert (s.posture_agree, s.posture_scored, s.posture_uncertain) == (2, 2, 1)
    assert (s.activity_agree, s.activity_scored) == (1, 2) and s.detection == 1
    text = report(rows, Limits(), 1, __import__("pathlib").Path("labels.csv"), None)
    assert "| Posture agrees with label | 100 % (2 of 2) (target met)" in text
    assert "| Activity agrees with label | 50 % (1 of 2) (below target)" in text


def test_an_empty_seat_counts_as_not_found():
    clips = {"gone.mp4": (frames(lambda i: person() if i < 5 else None), (400, 400))}
    [row] = compare([Label("gone.mp4", 0, None, None, "idle")], clips, Limits())
    assert row.activity == "absent" and (row.found, row.frames) == (5, 20)
