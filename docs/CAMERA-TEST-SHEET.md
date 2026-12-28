# Camera test sheet (for the client)

This is the one real-camera test. DEMPO was tested with a simulated IP camera (a video played as an RTSP stream, with a user name and password,
special characters, a wrong password, a dropped camera, a server that was down and came back). A real camera, your real network and your real office
can only be tested by you. Follow the steps in order. Each step says what you should see (PASS) and what to do if you do not.

**Time needed:** about 45 minutes, plus 30 minutes of watching. **You need:** the camera's address, user name and password; one office computer
(Windows, Mac or Linux, 8 GB RAM, on the same network as the camera, always on during the test, internet access); Python 3.12; the DEMPO Super Admin login.

Nothing is sent to DEMPO except numbers (state, posture, counts). Video never leaves the office computer. The only picture ever stored is the
one still image you ask for in step 6 to draw zones on; it is deleted after 24 hours or when you press delete.

---

## Step 1. Get the camera address (RTSP)

The address looks like `rtsp://USER:PASSWORD@CAMERA-IP:554/PATH`. Typical paths (check the manual; the numbers differ by model):

| Brand | Main stream (sharp, heavy) | Sub stream (use this one) |
|---|---|---|
| Hikvision | `/Streaming/Channels/101` | `/Streaming/Channels/102` |
| Dahua / Amcrest | `/cam/realmonitor?channel=1&subtype=0` | `/cam/realmonitor?channel=1&subtype=1` |
| TP-Link Tapo | `/stream1` | `/stream2` |
| Reolink | `/h264Preview_01_main` | `/h264Preview_01_sub` |
| Axis | `/axis-media/media.amp` | same, add `?resolution=640x360` |
| Uniview | `/media/video1` | `/media/video2` |

Use the **sub stream** (about 640x360 to 1280x720): the AI does not need more, and it keeps the network and computer calm.

- In the camera's own web page switch **RTSP on**, set the video to **H.264**, and make a dedicated user with a simple password (letters and numbers).
- If the password has `@`, `:` or `/`, write them as `%40`, `%3A`, `%2F` in the address. A simple password avoids the problem.
- Test the address in VLC first (Media > Open Network Stream). If VLC shows the picture, the address is right.

## Step 2. Install the AI program (office computer)

1. Copy the `ai` folder of the project to the office computer.
2. In that folder: `python -m venv .venv`, then `.venv\Scripts\activate` (Windows) or `source .venv/bin/activate`, then `pip install -r requirements.txt`.
3. Create the file `ai/.env` with two lines:
   ```
   BACKEND_URL=https://YOUR-DEMPO-API-ADDRESS/api/v1
   SERVICE_TOKEN=THE-SAME-VALUE-AS-AI_SERVICE_TOKEN-ON-THE-SERVER
   ```
   `BACKEND_URL` is the API address (not the app address). It ends with `/api/v1` (the program adds it if you forget).
   The `SERVICE_TOKEN` must equal `AI_SERVICE_TOKEN` on the server exactly. Whoever hosts DEMPO sets that value.
4. The first start downloads a small model (6.5 MB) from github.com: the computer needs internet access to it once.

## Step 3. Register the camera in DEMPO

Log in as Super Admin: *Cameras > Add*. Name (for example "Office floor"), branch, **type IP camera**, the RTSP address from step 1, frame interval 1 second. Save.

The password is hidden after saving (shown as `***`). That is correct.

Do not press "Connection test" and expect green if DEMPO runs in the cloud: the cloud server cannot see your office network. It will say so, and the camera status
is not changed by it. The AI program (step 5) is what turns the camera **Online**.

## Step 4. Run the self-check (the most important step)

On the office computer, in the `ai` folder:

```
python -m dempo_ai.check
```

It checks everything in the right order and tells you what to fix: model, server reachable, token accepted, camera address, camera answers, 4 pictures,
brightness and sharpness, people found, seats, and it tells DEMPO the camera works. Add `--snapshot` to save one picture with the seat boxes and
detected people into `ai/output/` (a local file: look at it, then delete it). To test only an address without DEMPO: `python -m dempo_ai.check --url "rtsp://..."`.

**PASS** = last line `ALL GOOD`. Every `PROBLEM` line has a `->` line telling you what to do. Fix the first one, run again. Common ones:

| You see | Meaning and fix |
|---|---|
| Cannot reach server | Wrong `BACKEND_URL`, or no internet on this computer. |
| Server refused the service token | `SERVICE_TOKEN` here is not exactly `AI_SERVICE_TOKEN` on the server. |
| AI_SERVICE_TOKEN is not set on the server | The host must set it and redeploy. |
| Nothing answers at IP:554 | Wrong IP or port, camera off, different network or VLAN, or a firewall. Try the camera's web page from this computer. |
| Camera did not give a picture (wrong user or path) | User name, password or stream path wrong. Test the same address in VLC. |
| Picture too dark / blurred / small / flat | Add light, clean the lens, focus, use the sub stream with at least 640 px width. |
| No person found | Normal if the room is empty. Ask someone to sit at a desk and run again. |
| Address has @ in password | Write it as `%40`, or choose a simpler password. |

## Step 5. Start the AI program and watch

```
python -m dempo_ai.run
```

Leave it running. Within a minute DEMPO shows the camera **Online** (Cameras page) and the **Live board** starts to show the person at a seat
(after step 6). If the camera is switched off or the network drops, the program says so in plain words, retries every 10 seconds
and continues by itself when the camera is back. If the internet drops, results wait on the computer and are sent when it returns.
New cameras you add in DEMPO are picked up within about 20 seconds without restarting.

To run it all the time, start it with Windows Task Scheduler / a service at boot (or the Docker profile `ai`).

## Step 6. Draw the seats (zones)

*Cameras > the camera > Zones*. Press **Get picture from camera**: within about 30 seconds the office AI program sends one picture (the program from step 5 must be running).
Draw a seat zone over each desk (click the corners, at least 3), choose the **employee** for that seat. Optional: an entry/exit zone at the door, a restricted zone.
Each employee needs to have accepted the monitoring notice (they are asked at login), otherwise their results are skipped on purpose.

**PASS** = the picture appears behind the grid and the zones save.

## Step 7. The real test (30 minutes)

Ask the seated employee to do these things while you watch the **Live board** (it refreshes every few seconds) and later the **Posture** page:

| Do this | Expect (within 1 to 2 minutes) |
|---|---|
| Sit and work normally | State **Working**, source camera |
| Sit still, do nothing, for about 10 minutes | Moves toward **Idle** (timing is a setting) |
| Slouch, head down, for a few minutes | Posture **bad**, with a reason |
| Walk away from the desk for 5 minutes | **Away / absent** |
| Come back | Working again |
| Two people at one desk | The seat owner is still the person whose body centre is in the zone |
| Unplug the camera for 1 minute, plug it back | Camera shows Offline (after 2 minutes), then Online again by itself |

**Where to put the camera:** close enough that each seated person is large in the picture. In a test on a wide office view, people near the camera were
almost all found (29 of 31), but only 7 of 20 in the far rows (`docs/AI-MEASUREMENT-ROUND-3.md`). For a big room use more than one camera.

**Honest note on accuracy:** the AI was measured on public videos: posture about 75% and movement about 50%, below the 80% target. Treat the AI score
as a helper for managers, keep human review, and do not use it alone for pay or discipline decisions. Real-camera angle, light and distance change results, so tell us what you see.

## Step 8. Report back

Send us: the output of `python -m dempo_ai.check` (it hides passwords, but read it before sending), the camera brand and model, the number of cameras and people per camera,
what worked, and what did not (with the time it happened). Delete any pictures in `ai/output/` when done.

## Quick fixes

| Problem | Fix |
|---|---|
| Camera stays Offline in DEMPO | The AI program is not running, or cannot reach the server or camera. Run `python -m dempo_ai.check`. |
| Online but nobody on the Live board | The seat zone has no employee, the employee has not accepted the monitoring notice, or nobody is inside the zone. |
| "No picture came" when asking for a picture | The AI program is not running, or it cannot open the camera. Check its window for the red message. |
| Picture lags or stutters | Use the sub stream, lower the camera frame rate to 10 to 15 fps, use a wired network. |
| Camera works in VLC but not here | The camera may allow only 1 or 2 viewers: close VLC and the phone app, then retry. |
| Many cameras make the computer slow | One AI computer handles a few cameras at 1 frame per second; measure CPU at handover and add a computer per group of cameras. |
