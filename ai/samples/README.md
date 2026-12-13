# Test clips

Video files are kept out of git. Put clips in this folder and run
`python -m dempo_ai.demo --source samples/<file>.mp4`.

`sample_office.mp4` is a **dummy clip** made from the Ultralytics sample images
(`python -m dempo_ai.make_sample`). It only shows that detection works; it is not an office scene.

## Test clips in use (Phase 1)

Free stock clips from [Pexels](https://www.pexels.com) (Pexels licence: free to use, no attribution required;
people in Pexels videos have given model releases). Download them into this folder with
`python -m dempo_ai.download_samples`. Results from `python -m dempo_ai.demo --frames 8` on 13 Dec 2026:

| File | Pexels video | Scene | Result (labelled frames) |
|---|---|---|---|
| `pexels_01_seated_computer.mp4` | [3253209](https://www.pexels.com/video/3253209/) | Woman at a computer, hips hidden by the desk | 1 good, 7 uncertain |
| `pexels_02_sleeping_on_desk.mp4` | [7581176](https://www.pexels.com/video/7581176/) | Man slumped asleep on the desk | 6 bad, 1 uncertain |
| `pexels_03_working_thinking.mp4` | [7581227](https://www.pexels.com/video/7581227/) | Office workers, one leaning while thinking | 14 good, 2 bad, 6 uncertain |
| `pexels_04_desk_upright_portrait.mp4` | [12894329](https://www.pexels.com/video/12894329/) | Woman at a desk, portrait video, close-up | 11 uncertain |
| `pexels_05_woman_at_work_portrait.mp4` | [12908972](https://www.pexels.com/video/12908972/) | Woman working upright, portrait video | 8 good |

"Uncertain" means the hips or ears are hidden or below the confidence limit (POST-05); Phase 2 adds per-minute
results and threshold profiles for seated desk views (POST-03, POST-04).

## Real office clips (for the final accuracy measurement)

At least **20 clips of at least 2 minutes** each, recorded **with the written consent** of everyone in them:
at least 10 with mostly good posture and 10 with mostly bad posture, mixing working and idle behaviour.

Each clip must meet these conditions (Requirements & Delivery Plan, Section 7.2):

| Condition | Value |
|---|---|
| Distance from camera | 1.5 to 4 metres |
| Visible | Head, both shoulders and arms |
| Angle | Front, or up to 45° to the side |
| Resolution | At least 1280 × 720 |
| Lighting | Normal office lighting, no strong backlight |
| People | One person per seat zone |

Clips outside these conditions are not counted in the accuracy measurement.
