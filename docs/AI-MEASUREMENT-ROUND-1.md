# AI measurement, round 1 (16 Dec 2026)

Round 1 of the method in the Requirements, Section 7.2. Made with `python -m dempo_ai.measure --sweep` on the five free
Pexels clips in `ai/samples/` (labels in `ai/samples/labels.csv`). These clips are short (8 to 10 s) and are **not**
the agreed test set: the Client's 20 clips of at least 2 minutes (due 20 Dec) are measured the same way in round 2.

## What changed in this round

1. **Rules aligned with Annex B.2** (they had drifted in Part 3.3): present in ≥ 50 % of frames (was 20 %); Idle after
   3 still minutes in a row and Inactive after 15 (was one minute of little or no movement); a minute is Bad when ≥ 60 %
   of its confident frames are bad (was 40 %) and Uncertain when fewer than 50 % are confident; forward neck inclination
   as an angle, 30° (was a distance ratio); shoulder tilt 10° (was missing). The browser webcam mode follows the same
   minute rules.
2. **Neck measured from one side.** From an angle one ear is always hidden, so the neck was never measured on 3 of 5
   clips. It now uses the side where ear and shoulder are both seen.
3. **Shoulder tilt only when the person faces the camera** (both ears seen). From about 45° the near shoulder looks
   15° lower even when the person sits straight (clip 05 was wrongly Bad).

No limit value was changed: the sweep shows the Annex B starting values are among the best on these clips.

## Result

Labels: `labels.csv` · 5 clips · 5 compared stretches · made 16 Dec 2026 22:04

| Measure | Result | Target |
|---|---|---|
| Person found in labelled frames | 98 % (48 of 49) (target met) | 95 % |
| Posture agrees with label | 100 % (3 of 3) (target met) | 80 % |
| Posture Uncertain (not counted, POST-05) | 1 | – |
| Activity agrees with label | 80 % (4 of 5) (target met) | 80 % |

Limits used: neck 30°, torso lean 20°, shoulder tilt 10°, bad minute ≥ 60 % of confident frames, movement limit 0.03 shoulder widths per frame, present ≥ 50 % of frames.

| Clip | Seconds | Posture label → result | Activity label → result | Person found | Reasons |
|---|---|---|---|---|---|
| pexels_01_seated_computer.mp4 | 0–10 | good → good ✓ | working → working ✓ | 10/10 | – |
| pexels_02_sleeping_on_desk.mp4 | 0–10 | bad → bad ✓ | idle → working ✗ | 9/10 | head pushed forward, torso leaning, low detection confidence |
| pexels_03_working_thinking.mp4 | 0–9 | – → bad | working → working ✓ | 9/9 | head pushed forward, torso leaning, shoulders tilted |
| pexels_04_desk_upright_portrait.mp4 | 0–10 | good → uncertain (not counted) | working → working ✓ | 10/10 | – |
| pexels_05_woman_at_work_portrait.mp4 | 0–10 | good → good ✓ | working → working ✓ | 10/10 | – |

## Other limits tried (sweep)

Posture, best five:

| Limits | Agreement | Uncertain |
|---|---|---|
| max_neck_deg 30, max_torso_lean_deg 15, max_shoulder_tilt_deg 8 | 100 % (3/3) | 1 |
| max_neck_deg 30, max_torso_lean_deg 15, max_shoulder_tilt_deg 10 | 100 % (3/3) | 1 |
| max_neck_deg 30, max_torso_lean_deg 15, max_shoulder_tilt_deg 12 | 100 % (3/3) | 1 |
| max_neck_deg 30, max_torso_lean_deg 15, max_shoulder_tilt_deg 15 | 100 % (3/3) | 1 |
| max_neck_deg 30, max_torso_lean_deg 20, max_shoulder_tilt_deg 8 | 100 % (3/3) | 1 |

Movement limit:

| working_motion | Agreement |
|---|---|
| 0.01 | 80 % (4/5) |
| 0.015 | 80 % (4/5) |
| 0.02 | 80 % (4/5) |
| 0.03 | 80 % (4/5) |
| 0.04 | 80 % (4/5) |
| 0.05 | 80 % (4/5) |

A sweep on few clips can overfit; change a default only when the better value also makes sense on the picture.

## Notes on the misses

- **Clip 02 activity:** the man is asleep, but the *camera* slides sideways during the clip, which reads as movement.
  Office cameras are fixed, so this is not tuned for; real clips must come from a fixed camera.
- **Clip 04 Uncertain:** the person is found with confidence 0.3 to 0.45, below the 0.5 limit of POST-05 (she is small
  in a portrait frame, partly hidden by a monitor). Uncertain is the correct answer and is not counted.
- **Clip 03** has no posture label: the man leans back, then hunches to write, so the clip is mixed.
