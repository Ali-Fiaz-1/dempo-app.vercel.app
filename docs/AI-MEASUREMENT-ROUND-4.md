# AI measurement, round 4: working or idle (28 Dec 2026)

**Material:** 12 new free videos from Mixkit (`ai/samples/round4/SOURCES.md`). 8 of them were labelled by eye **before** the AI was run,
giving 9 stretches (5 working, 4 idle). The other 4 show no shoulders or a human cannot say.

## The current rule (body-point movement)

**Right for 4 of 9 (44 %). Target 80 %.** It said "working" for a man leaning back with his hands behind his head, a bored man with his
chin on his hand and a man staring at the screen; it said "idle" for a man opening and using his laptop.

| Other movement limit | 0.01 | 0.015 | 0.02 | 0.03 (now) | 0.04 | 0.05 |
|---|---|---|---|---|---|---|
| Right of 9 | 4 | 5 | 5 | 4 | 4 | 4 |

So **no limit fixes it.** The average movement of the body points overlaps completely: still people gave 0.01 to 0.66 and working people 0.01
to 0.98 (rounds 1, 2 and 4). Points the camera cannot see are guessed and jump around, which looks like movement; small typing hardly moves them.

## A better signal (tried, not yet proven, not in the app)

How much of the picture changes around the person from one second to the next (15 stretches of rounds 1 and 4):
working people mostly 0.3 to 0.5 of their box, still people 0.0 to 0.19. With a limit of 0.2 it is right for 12 of 15 (80 %): all 6 still
stretches, 6 of 9 working ones.

**This is not proof.** The limit was chosen on the same clips it is measured on. It must be checked on clips not used to choose it. It can also
be fooled by a moving camera, a screen or a person walking behind.

## What this means

Do not trust "working / idle" yet. It feeds the *Active time* part of the efficiency score (35 % by default). Until it is proven, the Super Admin
can lower that weight in **Settings > Scoring**.
