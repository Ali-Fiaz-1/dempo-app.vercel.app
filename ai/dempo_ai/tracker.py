"""A very small person tracker: matches each detection to the nearest person of the previous frame.

Good enough to count people through a door at 1 frame per second. It keeps no pictures and no identity, only numbers.
"""

import math
from dataclasses import dataclass

from dempo_ai.keypoints import PersonPose


@dataclass
class Track:
    id: int
    center: tuple[float, float]  # pixels
    missed: int = 0


class SimpleTracker:
    def __init__(self, max_distance_fraction: float = 0.25, max_missed: int = 3):
        self.max_distance_fraction = max_distance_fraction
        self.max_missed = max_missed
        self._tracks: list[Track] = []
        self._next_id = 1

    def update(self, people: list[PersonPose], width: int) -> list[Track]:
        limit = self.max_distance_fraction * width
        unmatched = list(range(len(people)))
        pairs = sorted(
            ((math.dist(t.center, people[i].center), t, i) for t in self._tracks for i in unmatched),
            key=lambda item: item[0],
        )
        used_tracks: set[int] = set()
        used_people: set[int] = set()
        for distance, track, index in pairs:
            if distance > limit or track.id in used_tracks or index in used_people:
                continue
            track.center, track.missed = people[index].center, 0
            used_tracks.add(track.id)
            used_people.add(index)
        for track in self._tracks:
            if track.id not in used_tracks:
                track.missed += 1
        self._tracks = [t for t in self._tracks if t.missed <= self.max_missed]
        for index, person in enumerate(people):
            if index not in used_people:
                self._tracks.append(Track(id=self._next_id, center=person.center))
                self._next_id += 1
        return [t for t in self._tracks if t.missed == 0]
