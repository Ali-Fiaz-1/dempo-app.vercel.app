from dempo_ai.tracker import SimpleTracker
from dempo_ai.zones import EntryExitCounter, Zone, best_in_zone, point_in_polygon
from tests.helpers import person

SQUARE = [(0.2, 0.2), (0.6, 0.2), (0.6, 0.8), (0.2, 0.8)]


def test_point_in_polygon():
    assert point_in_polygon(0.4, 0.5, SQUARE)
    assert not point_in_polygon(0.7, 0.5, SQUARE)
    assert not point_in_polygon(0.4, 0.9, SQUARE)


def test_seat_belongs_to_the_clearest_person_inside():
    zone = Zone("z1", "Seat 1", "work_seat", SQUARE, True)
    inside = person(box=(100, 50, 140, 90), confidence=0.6)
    better = person(box=(110, 50, 150, 90), confidence=0.9)
    outside = person(box=(300, 50, 340, 90), confidence=0.99)
    assert best_in_zone([inside, better, outside], zone, 400, 100) is better
    assert best_in_zone([outside], zone, 400, 100) is None


def walk(counter, ys, width=400, height=100):
    tracker = SimpleTracker()
    for y in ys:
        p = person(box=(150, y - 10, 190, y + 10))
        counter.update(tracker.update([p], width), width, height)
    for _ in range(5):  # the person is gone
        counter.update(tracker.update([], width), width, height)


def door():
    return EntryExitCounter(Zone("d1", "Door", "entry_exit", [(0.2, 0.0), (0.6, 0.0), (0.6, 1.0), (0.2, 1.0)]))


def test_walking_toward_the_camera_is_entering_and_away_is_leaving():
    entering, leaving = door(), door()
    walk(entering, [20, 40, 60, 80])
    walk(leaving, [80, 60, 40, 20])
    assert entering.take() == (1, 0)
    assert leaving.take() == (0, 1)
    assert entering.take() == (0, 0)  # taking resets


def test_standing_in_the_door_is_not_a_pass():
    standing = door()
    walk(standing, [50, 51, 50, 52])
    assert standing.take() == (0, 0)


def test_camera_the_other_way_flips_directions():
    flipped = door()
    flipped.toward_camera_is_entry = False
    walk(flipped, [20, 40, 60, 80])
    assert flipped.take() == (0, 1)


def test_tracker_keeps_ids_for_moving_people_and_starts_new_ones():
    tracker = SimpleTracker()
    a = tracker.update([person(box=(10, 10, 50, 50))], 400)
    b = tracker.update([person(box=(20, 10, 60, 50))], 400)
    assert a[0].id == b[0].id
    c = tracker.update([person(box=(20, 10, 60, 50)), person(box=(300, 10, 340, 50))], 400)
    assert len({t.id for t in c}) == 2
