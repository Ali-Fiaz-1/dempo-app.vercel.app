# DEMPO user manual

DEMPO shows who is at work, how the day is going and how each person is doing. This manual is for everyday users. The setup and server
side is in `ADMIN-GUIDE.md`. What you see depends on your role: **Employee**, **Branch Manager**, **HR Manager** or **Super Admin**.

## 1. Getting started

1. **Set your password.** Your administrator creates your account. You get an email with a link; open it and choose a password (at least 8
   characters with upper case, lower case, a number and a symbol). The link works once.
2. **Sign in** with your email and password. Tick *Remember me* to stay signed in for 30 days (otherwise 7). After 5 wrong passwords the account is
   locked for 15 minutes. *Forgot password?* sends a new one-time link.
3. **Read the monitoring notice** the first time. It says what is measured (posture and activity through the camera) and that only scores and
   events are kept, never video. You must accept it to continue.
4. **Install the app (optional).** In Chrome or Edge choose *Install DEMPO*. On iPhone: Safari, Share, *Add to Home Screen*. The app opens
   full screen and starts quickly. It needs a connection for live data; offline it shows a message.

The menu is on the left on a computer and at the bottom on a phone (*More* holds the rest). The search icon finds any page. The bell shows
unread notifications. The sun/moon icon switches dark and light.

## 2. Employee

| Page | What you do |
|---|---|
| **Dashboard** | Today at a glance: your attendance status, check-in time, tasks due, your score and the latest announcements. |
| **Attendance** | **Check in** when you arrive and **Check out** when you leave. If face check-in is on for your branch you look at the camera (blink or turn your head when asked) and it confirms it is you. Your **break** minutes for the day are shown (counted when the camera sees you away from your seat for 5 minutes or more, within the allowance set for your branch). A late arrival shows the minutes late. Your month calendar shows Present, Late, Absent, Leave, Holiday. If you forgot, ask your manager to correct it. |
| **Leave** | *Request leave*: type (Annual, Sick or Casual), dates and a reason. You see your balance and the status (Pending, Approved, Rejected). You can cancel a pending request. |
| **Tasks** | Your task board: To do, In progress, Review, Done. Open a task to read it, comment or attach a file; use the move menu to send it to the next column. |
| **Webcam mode** | Use this computer's camera for posture and activity. Choose the camera, press *Start*. Only a one-minute summary leaves your computer, never video. Press *Stop* any time. |
| **Scores** | Your daily efficiency score with the parts that make it up (attendance, posture, activity, tasks), a trend, your goal, and a short forecast. |
| **Alerts** | Alerts about you (for example long inactivity or bad posture). |
| **Reports** | Your own attendance, tasks, posture and performance, as PDF, Excel or CSV. |
| **Notifications** | Everything sent to you. Mark as read one by one or all. |
| **My profile** | Edit your name, phone and photo, change your password, turn **push notifications** on or off. |

**Push notifications.** On the Alerts page press *Turn on* and allow the browser question. Alerts then reach you even when the app is closed
(Chrome on Windows and Android; on iPhone only after *Add to Home Screen*).

## 3. Branch Manager

You see only your own branch. In addition to everything an employee has:

- **Live board** — every employee of the branch now: Working, Idle, Inactive, Absent, On leave, Checked out, with posture and the time since the
  state began. Filter by state. Press a person for details. *Watch screen* or *Watch webcam* asks the employee first; they must accept
  and every view is logged. **Wall display** opens a full-screen board for an office TV (F11 for full screen).
- **Employees** — the branch list with search (name, ID, email) and filters.
- **Attendance** — the daily table, corrections with a reason (the entry is labelled *Edited by*), and the month calendar per person.
- **Leave** — approve or reject requests of your branch, with an optional note.
- **Tasks** — create a task (title, person, due date, priority), watch the board, review work, comment.
- **Announcements** — write a message for your branch; withdraw it later.
- **Scores** — rankings by day, week or month, top performers, people below the low-performer line, branch trend.
- **Alerts** — see and **acknowledge** alerts of your team (inactivity, posture, score drop, camera offline, restricted zone, late, overwork).
  Acknowledging records who handled it.
- **AI suggestions** — written advice with the evidence behind it (for example "Hira was idle 38% on 4 of the last 5 days"). *Accept*, *Dismiss* or mark *Done*.
  *Check now* runs the rules immediately; they also run every night. Each employee also has a short **score forecast**.
- **Reports** — Performance, Employee, Attendance, Tasks, Posture, Posture log and Branch comparison for a period, as PDF, Excel or CSV.

## 4. HR Manager

All branches. HR has no live board (it is about people, not monitoring). HR can:

- **Employees** — add, edit, deactivate; fields: photo, name, email, phone, gender, birth date, **CNIC** (13 digits, stored encrypted and visible only to HR and the Super Admin), address, branch, department, position, joining date, shift, status. **Import** many people from a CSV file (a template can be downloaded; the result lists any rejected rows).
- **Documents** on each employee (contract, ID copy and so on): upload and download (allowed file types only, size limited).
- **Face enrolment** — see who has enrolled their face; reset one person's face if their look changed.
- **Users & roles** — create **Employee** accounts, resend the set-password email, deactivate and reactivate users.
- **Shifts & holidays** — shifts per branch (start, end, grace minutes) and the holiday list per branch.
- **Attendance, Leave, Announcements, Scores, Reports, Alerts, AI suggestions** as the manager, but for every branch.

## 5. Super Admin

Everything above for all branches, plus:

- **Branches** — add and edit branches (name, code, city, working days and hours, office network for check-in, face mode), assign the manager, deactivate.
- **Users & roles** — create users of any role; edit what each role may do (role permissions).
- **Cameras** — register cameras per branch, draw **seat zones** and restricted zones, see camera health, open the live view.
- **Kiosk** — a face check-in screen for a tablet at the door.
- **Settings** — see `ADMIN-GUIDE.md`.
- **Audit log** — who did what and when (logins, user changes, edits, views of screens), with filters.

## 6. How the score works (short)

A day's **efficiency score** (0–100) is made from attendance, posture, activity and tasks, each with a weight the Super Admin sets in
*Settings > Scoring* (the weights must add up to 100). Bands: Excellent, Good, Needs improvement, Low. Holidays and approved leave never
lower a score. People with no data show no score instead of 0.

## 7. Posture and activity measuring

A camera or *Webcam mode* looks at body position only. It never records video or sound. Per minute it keeps a small summary: posture (good, bad,
uncertain), activity (working, idle, inactive, away) and when you were at your seat. Bad posture counts only after a stable stretch, not for a
single moment. The camera cannot see your screen content. Your manager can open a live view only after you accept the request, and every
view is written to the audit log.

## 8. Quick answers

- *I cannot check in with my face.* Check light and distance (arm's length, face lit from the front). If it still fails, check in manually
  (tap *Check in*, the entry is labelled "manual") or ask HR to reset your face and enrol again.
- *Why am I marked late?* Check-in after shift start plus the grace minutes. The exact minutes are shown.
- *Why is my score missing today?* No data yet for the day. Scores are final after the nightly run.
- *I did not get an email.* Check spam; ask HR or the admin to use *Resend setup email*. If the company has not connected email yet, the link is not sent.
- *The page is slow the first time.* Scores are calculated when first asked; the next time it is quick.
