# AI measurement, round 3: a busy office (28 Dec 2026)

**Update (round 4):** the app now reads each picture twice, at 1280 and at 640. Found and posture numbers here are unchanged; the time per
picture is now about 0.8 s, so plan one camera per laptop at one picture per second. See `AI-MEASUREMENT-ROUND-4.md`.

**Question:** can the camera AI handle a wide view of a full office, like a camera high on the wall?

**Material:** one public video, "Open office space" (Mixkit free licence, source in `ai/samples/round3/SOURCES.md`). Two moments of it
(second 1 and second 10) were labelled by eye **before** the AI was run: 51 people. For 26 of them a human can clearly say good or bad
posture. Target from the MOU: 80 % agreement for posture.

## Results

| Picture size given to the AI | People found | Back rows | Middle | Front | Things wrongly marked | Posture right (when the AI decides) | AI says "uncertain" |
|---|---|---|---|---|---|---|---|
| 640 (the old setting) | 15 of 51 (29 %) | 0 of 20 | 10 of 21 | 5 of 10 | 0 | 3 of 3 | 6 |
| 960 | 28 of 51 (55 %) | 2 of 20 | 17 of 21 | 9 of 10 | 2 | 4 of 4 | 12 |
| **1280 (the new setting)** | **36 of 51 (71 %)** | 7 of 20 | 19 of 21 | 10 of 10 | 3 | **8 of 9** | 12 |
| 1600 | 41 of 51 (80 %) | 12 of 20 | 19 of 21 | 10 of 10 | 2 | 8 of 14 | 10 |
| 1920 | 42 of 51 (82 %) | 12 of 20 | 20 of 21 | 10 of 10 | 3 | 10 of 18 | 7 |

"Things wrongly marked" includes a backpack and a second box around a person already found.

Time per picture on the test laptop (no graphics card): about 0.14 s at 640 and 0.44 s at 1280, so three times slower.
Both are fast enough for one picture per second from up to two cameras.

**Old setting (640).** Orange circle = a person the AI missed.

![Old setting](images/ai-round3-t1_640.jpg)

**New setting (1280), the same moment.** Green = good, red = bad, grey = uncertain.

![New setting](images/ai-round3-t1_1280.jpg)

**New setting (1280), second 10.**

![New setting, second 10](images/ai-round3-t10_1280.jpg)

## What was changed

`POSE_IMAGE_SIZE` is now 1280 (was 640). The five older single-person clips of round 1 gave the same result with both sizes
(person found 48 of 49 pictures, posture 3 of 3, movement 4 of 5), so close-up views did not get worse. Bigger sizes find a few more people but
the posture answers become unreliable, so 1280 was kept.

## Honest reading

- **People near the camera work well:** 29 of 31 in the front and middle were found. **Far rows do not:** 7 of 20.
- **Posture "8 of 9" is not proof of the 80 % target.** Of the 26 clear people the AI gave a correct answer for only 8; it said "uncertain" for
  12, missed 5 and was wrong once. The sample is small. "Uncertain" is the safe answer and is never counted against an employee.
- The size 1280 was chosen on these same two pictures, so a different office can give other numbers.
- **Movement (working / idle) was not measured here.** The clip is a time-lapse. The last result stays 3 of 6 (50 %, round 2), below the target.
- The labels were made by one person (Claude), not by the client.
- The MOU asks for the final measurement on the client's own clips with consent. That is still open.

## What this means for installing cameras

Put a camera close enough that each seated person is large in the picture. For a big room use more than one camera. With several cameras on one
computer without a graphics card, plan about 0.45 s of computing for each camera picture (two cameras at one picture per second). For more
cameras use a stronger computer, a longer time between pictures, or `POSE_IMAGE_SIZE=640` for close-up cameras.

Repeat this test: `cd ai && python -m dempo_ai.measure_crowd --sizes 640 960 1280 1600 1920` (first put the video in `ai/samples/round3/`).
