# AI measurement, round 4: working or idle (28 Dec 2026)

**Material:** 12 new free videos from Mixkit (`ai/samples/round4/SOURCES.md`). 8 of them were labelled by eye **before** the AI was run,
giving 9 stretches (5 working, 4 idle). The other 4 show no shoulders or a human cannot say.

## The current rule (body-point movement)

**With the 1280 size only: right for 4 of 9 (44 %); after the fix below: 6 of 9 (67 %). Target 80 %.** At 1280 only it said "working" for a man leaning back with his hands behind his head, a bored man with his
chin on his hand and a man staring at the screen; it said "idle" for a man opening and using his laptop.

| Other movement limit | 0.01 | 0.015 | 0.02 | 0.03 (now) | 0.04 | 0.05 |
|---|---|---|---|---|---|---|
| Right of 9 | 4 | 5 | 5 | 4 | 4 | 4 |

So **no limit fixes it.** The average movement of the body points overlaps completely: still people gave 0.01 to 0.66 and working people 0.01
to 0.98 (rounds 1, 2 and 4). Points the camera cannot see are guessed and jump around, which looks like movement; small typing hardly moves them.

## A better signal: tried on unseen videos, failed

How much of the picture changes around the person from one second to the next looked good on rounds 1 and 4 (12 of 15 with a limit of 0.2).
The limit was then fixed at 0.2 and run on 6 other labelled videos (round 2): **4 of 6 (67 %)**, below 80 %. It called a man leaning back with
his feet up "working" and a seated woman talking "idle". **It is not in the app.**

## Found and fixed: the big picture size made close cameras worse

The 1280 size chosen in round 3 (for far people) had only been checked on the 5 clips of round 1. On close views it put body points in worse
places. Each picture is now read twice: near people (at least 40 % of the picture height) come from the 640 reading, far people from 1280.

| Test | 640 only | 1280 only | Both (now) |
|---|---|---|---|
| Round 2, six clips: posture | 5 of 5 | 4 of 5 | 5 of 5 |
| Round 2, six clips: working / idle | 3 of 6 | 2 of 6 | 3 of 6 |
| Round 4: working / idle | 6 of 9 | 4 of 9 | 6 of 9 |
| Round 3 office: people found | 15 of 51 | 36 of 51 | 36 of 51 |
| Round 3 office: posture | 3 of 3 | 8 of 9 | 8 of 9 |

Round 1 is unchanged (posture 3 of 3, working / idle 4 of 5). The price is time: about 0.8 s per picture on a laptop without a graphics card
(0.6 s before), so one camera at one picture per second.

The choice to use two sizes was made after seeing these clips, so a new office can give other numbers.

## What this means

Working / idle is still **not reliable** (round 2: 50 %, round 4: 67 %, target 80 %). It feeds the *Active time* part of the efficiency score
(35 % by default). Until it is proven, the Super Admin can lower that weight in **Settings > Scoring**.
