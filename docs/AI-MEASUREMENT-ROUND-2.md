# AI measurement, round 2

Labels: `labels.csv` · 9 clips · 9 compared stretches · made 17 Dec 2026 12:27

| Measure | Result | Target |
|---|---|---|
| Person found in labelled frames | 100 % (116 of 116) (target met) | 95 % |
| Posture agrees with label | 75 % (6 of 8) (below target) | 80 % |
| Posture Uncertain (not counted, POST-05) | 0 | – |
| Activity agrees with label | 50 % (3 of 6) (below target) | 80 % |

Limits used: neck 30°, torso lean 20°, shoulder tilt 10°, bad minute ≥ 60 % of confident frames, movement limit 0.03 shoulder widths per frame, present ≥ 50 % of frames.

| Clip | Seconds | Posture label → result | Activity label → result | Person found | Reasons |
|---|---|---|---|---|---|
| round2_02_upright_typing_laptop_woman.mp4 | 0–8 | good → good ✓ | working → working ✓ | 8/8 | – |
| round2_03_upright_typing_desktop_man.mp4 | 0–10 | good → good ✓ | working → working ✓ | 10/10 | – |
| round2_04_slouching_hand_on_head_woman.mp4 | 0–19 | bad → bad ✓ | idle → idle ✓ | 19/19 | head pushed forward, shoulders tilted |
| round2_05_slouching_laptop_distressed.mp4 | 0–14 | bad → bad ✓ | – → working | 14/14 | head pushed forward |
| round2_06_slouching_hunched_man_vertical.mp4 | 0–11 | bad → good ✗ | – → working | 11/11 | – |
| round2_07_head_down_desk_sleeping.mp4 | 0–12 | bad → bad ✓ | idle → working ✗ | 12/12 | head pushed forward, torso leaning |
| round2_09_leaning_back_feet_up.mp4 | 0–15 | – → good | idle → working ✗ | 15/15 | – |
| round2_11_still_writing_woman.mp4 | 0–12 | good → bad ✗ | – → working | 12/12 | head pushed forward |
| round2_18_talking_seated_woman.mp4 | 0–15 | good → good ✓ | working → idle ✗ | 15/15 | – |

## Other limits tried (sweep)

Posture, best five:

| Limits | Agreement | Uncertain |
|---|---|---|
| max_neck_deg 30, max_torso_lean_deg 15, max_shoulder_tilt_deg 8 | 75 % (6/8) | 0 |
| max_neck_deg 30, max_torso_lean_deg 15, max_shoulder_tilt_deg 10 | 75 % (6/8) | 0 |
| max_neck_deg 30, max_torso_lean_deg 15, max_shoulder_tilt_deg 12 | 75 % (6/8) | 0 |
| max_neck_deg 30, max_torso_lean_deg 15, max_shoulder_tilt_deg 15 | 75 % (6/8) | 0 |
| max_neck_deg 30, max_torso_lean_deg 20, max_shoulder_tilt_deg 8 | 75 % (6/8) | 0 |

Movement limit:

| working_motion | Agreement |
|---|---|
| 0.01 | 50 % (3/6) |
| 0.03 | 50 % (3/6) |
| 0.04 | 50 % (3/6) |
| 0.05 | 50 % (3/6) |
| 0.015 | 33 % (2/6) |
| 0.02 | 33 % (2/6) |

A sweep on few clips can overfit; change a default only when the better value also makes sense on the picture.

## Notes (17 Dec 2026)

- Material: 23 free stock clips (Mixkit licence, sources in `ai/samples/round2/SOURCES.md`), 9 of them labelled by eye with
  clear single-person scenes. This is **not** the client's 20 real clips with consent; it is a stand-in until those exist.
- Result: posture 6 of 8 (75 %), movement 3 of 6 (50 %). Below the 85 % target, so the target is **not yet proven**.
- Misses: a side-view hunched man read as good (side view, the ear-to-shoulder angle is weak); a woman writing from the side
  read as bad; a sleeping man and a man leaning back read as "working" (small movements from breathing and the camera
  position); a woman talking read as idle (talking moves little of the shoulders).
- Per the rule in round 1, no default was changed: the sweep did not improve movement, and 9 clips are too few to tune on.
- Idea for later: judge movement on hands and head too, not only shoulders; confirm on the real clips from the client.
