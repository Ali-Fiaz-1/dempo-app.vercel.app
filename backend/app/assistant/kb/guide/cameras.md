# Cameras (/cameras)
## What it is for
Lists the office cameras with their health (Online, Degraded, Offline), lets you draw seat zones on them and open a live view. The Super Admin adds and edits cameras.
## Who sees it
Branch Managers (cameras of their own branch) and Super Admins (all branches) have Cameras in the menu (under Monitoring). Employees and HR Managers do not.
### Employee
- Not available to Employees.
### Branch Manager
- Open Cameras. Each card shows the name, branch, type, a badge (Online, Degraded, Offline, Switched off), "Last frames" time with fps and the frame interval, the number of zones and the "Last test" message.
- Press Refresh to reload the health.
- Press Zones to see the zones drawn on the camera. You can look but not change them. If there is no picture, press Show camera picture.
- Press Live view to watch the camera. The window is titled "Live: <camera name>". Every view is logged with who watched, when and for how long. Press Close when finished.
- You cannot add, edit, test or delete cameras. The Super Admin does that.
### HR Manager
- Not available to HR Managers.
### Super Admin
- Press Add camera. Choose the Branch and the type: IP camera or Simulated. Enter Name (at least 2 letters). For an IP camera enter Stream address (it must start with rtsp:// or rtsps://, for example rtsp://user:password@192.168.1.20/stream1). For Simulated enter Video file such as office.mp4 (mp4, avi, mov or mkv, no folders). Set the slider "Analyse one frame every N s" (1 to 10). Press Save.
- On a card press the More menu: Edit (change name, address, interval, and the Camera on switch), Connection test, or Delete (a confirmation asks; stored results are kept).
- Press Zones, then Get picture from camera (IP cameras). The picture arrives from the office AI program within about 30 seconds. The page waits up to 90 seconds. Press Take a new picture to replace it.
- Press Draw a new zone. Click at least 3 corners on the picture, then press Finish (Undo corner removes the last one, Cancel stops). In the New zone window enter Name, choose Type (Seat (one employee), Entry / exit (door count) or Restricted area) and, for a seat, the Employee at this seat. Press Save.
- To change a zone, click it, drag its corners and press Save shape (Undo cancels). Use the zone menu: Name, type and employee, or Delete.
## Tips and common problems
- A camera shows Offline: no frames for 2 minutes. Check that the AI program is running in the office, and the stream address and network.
- A camera shows Degraded: the frame rate was below half of the setting for 2 minutes.
- The Connection test fails or says it cannot reach the camera: when DEMPO runs in the cloud it cannot see the office network. The message says so and the status does not change. The AI program in the office makes the camera Online.
- "No picture came. Is the AI program running in the office?": start the AI program or run python -m dempo_ai.check on the office computer, then try again.
- The zone picture is kept for 24 hours. It can be deleted earlier by the Super Admin.
- A person counts for a seat when the middle of their body is inside the zone.
- "This branch already has a camera with that name." or "This camera already has a zone with that name.": use a different name.
- "This seat is already assigned to another employee. Remove them first.": clear the seat first, then assign the new person.
- "<Name> already has a seat zone": one employee can have only one seat zone.
- "The employee belongs to another branch.": pick someone from the camera's branch.
- Live view shows a note instead of video: live video is not available for that camera. Switched-off cameras cannot be viewed.
- Browser webcams made by the system show "Always on" and have no buttons.
