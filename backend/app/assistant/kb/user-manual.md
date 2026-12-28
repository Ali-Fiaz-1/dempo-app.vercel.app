# DEMPO user manual

DEMPO shows who is at work, how the day is going and how each person is doing. This manual is for everyday users. The setup and server
side is in `ADMIN-GUIDE.md`. What you see depends on your role: **Employee**, **Team Lead**, **Branch Manager**, **HR Manager** or **Super Admin**.

## 1. Getting started

1. **Activate your account.** Your administrator creates your account and gives you your user name (your email address) and a temporary
   password. You also get an email with an activation link. Within **24 hours** open the link (it works once, and only with your own email
   address), enter the temporary password and choose your own password (at least 8 characters with upper case, lower case and a number). Then
   scan the picture with the **Google Authenticator** app, type the first 6-digit code and save your 8 recovery codes. If the link expired, ask
   your administrator to send a new one.
2. **Sign in** with your email and password, then the 6-digit code from the authenticator app. Tick *Remember me* to stay signed in for 30 days (otherwise 7). After 5 wrong passwords the account is
   locked for 15 minutes. *Forgot password?* sends a new link that works once, for 30 minutes.
3. **Read the monitoring notice** the first time. It says what is measured (posture and activity through the camera) and that only scores and
   events are kept, never video. You must accept it to continue.
4. **Install the app (optional).** In Chrome or Edge choose *Install DEMPO*. On iPhone: Safari, Share, *Add to Home Screen*. The app opens
   full screen and starts quickly. It needs a connection for live data; offline it shows a message.

The menu is a strip of icons on the left on a computer (hold the mouse over one to see its name, or press the menu button to show the names) and at the bottom on a phone (*More* holds the rest). The search icon finds any page. The bell shows
unread notifications. The sun/moon icon switches dark and light.

## 1b. The DEMPO assistant (help by typing or talking)

Press the **headset icon** at the top of any page. Ask in plain words, in English, Urdu or Roman Urdu, for example "How do I request leave?", "Where is my salary?" or "Why was I marked late?".

- **Ask what you can do.** Ask *What can I do here?* on any page for the steps that fit your role on that page, or *What can I do in DEMPO?* for everything your role can do. Ask *How do I ...?* for any feature. If a task belongs to another role (for example approving leave) it tells you who to ask.
- **Type or speak.** Type in the box, or press the **microphone** and talk (Chrome, Edge or Safari; the browser asks to use the microphone the first time). Choose *English* or *Urdu* for what you say and what is read back. Turn on **Read answers aloud** to hear the answers. It reads a short version in one clear voice at a normal pitch (the best natural voice your device has); the full text stays on the screen. Use *Hear it* in the voice settings to test it. Turn on **Hands-free** to talk back and forth: it listens while it speaks, stops as soon as you start a new sentence, and listens again after each answer. Headphones give the best result; on speakers it may sometimes hear itself.
- **Short or Detailed.** *Short* gives the first few points in plain words. *Detailed* gives every step and what to do if it fails.
- **It can do things for you, but only after you confirm.** It can open a page, fill and send a leave request ("take sick leave on 21 and 22 December"), check you in or out, and mark all notifications as read. A card shows exactly what will happen; press *Confirm* or *Not now*. Nothing happens by itself. Face check-in cannot be done by the assistant: use the Attendance page.
- **It only tells what is in the DEMPO manuals.** If it does not know, it says so and tells you who to ask (HR or the Super Admin). It never asks for your password.
- **Privacy.** Your questions are not saved (only that a question was asked, for the hourly limit of 30 questions). When the smart mode is on, the question and the current page name go to the AI service (Claude by Anthropic, or Google Gemini) to write the answer; your name, email, salary, attendance and other records are never sent. The built-in guide mode sends nothing outside.
- Without the smart mode the assistant still answers, using the built-in guide (a written guide for every page and every role), in English only.

## 2. Employee

| Page | What you do |
|---|---|
| **Dashboard** | Employees see their efficiency, attendance, tasks and past performance, today's check-in, task progress and announcements. Managers, HR and the Super Admin see the branch name, four numbers (employees, present today, average efficiency, tasks completed) and four boxes: *Attendance Overview* (people present each day, last 7 days), *Efficiency Trend* (average score, last 14 days), *Low Performers* (lowest average score this week) and *Recent Activities* (check-ins, new tasks, leave requests). |
| **Attendance** | **Check in** when you arrive and **Check out** when you leave. If your branch uses face check-in, press **Check in with face**, look at the camera and follow the instruction on the screen. You register your face once, in *My profile*. Your **break** minutes for the day are shown (counted when the camera sees you away from your seat for 5 minutes or more, next to the allowance of your shift). A late arrival shows the minutes late. Your month calendar shows Present, Late, Absent, Leave, Holiday. If you forgot to check in or out, open **Corrections** and press *Ask for a correction* (your own days of the last 14 days, one request per day). Your manager or HR approves or rejects it; you get a notification. **Roster** shows the shifts of your branch for the week. Press *Ask to swap a day* to swap a working day with a colleague: the colleague agrees first, then the manager approves. |
| **Leave** | *Request leave*: type (Annual, Sick or Casual), dates and a reason. You see your balance and the status (Pending, Approved, Rejected). You can cancel a pending request. |
| **Tasks** | Your task board: To do, In progress, Review, Done, with a month strip on top (pick a month to see how many tasks are due in each column and how many are overdue). Open a task to read it or comment; use the move menu to send it to the next column. |
| **My webcam** | Use this computer's camera for posture and activity. Choose the camera, press *Start*. Only a one-minute summary leaves your computer, never video. Press *Stop* any time. |
| **Scores** | Your daily efficiency score with the parts that make it up (attendance, activity, posture, tasks), the reasons, a trend and your goal. A short forecast is on the Dashboard. |
| **Alerts** | Alerts about you (for example long inactivity or bad posture). |
| **My Wallet** | Pick a month: your monthly salary, working days, days present, late days, absent days, leave days and your tasks of the month (To do, In progress, In review, Done). The *estimated take-home* is the salary minus one day's pay for each absent day (approved leave and holidays are paid). It is an estimate, not a payslip; tax, bonus and advances are not included. If the salary shows "Not set yet", ask HR. |
| **Meetings** | Meetings with a pasted Google Meet or Zoom link (DEMPO does not run the call). Everyone sees their invitations and can *Accept* or *Decline*, and gets a reminder 15 minutes before. Team Leads, Branch Managers, HR and the Super Admin press *New meeting* and invite a department, a team, a group or one person (a Team Lead only their own teams and people). Moving a meeting asks everyone to answer again; cancelling tells everyone. |
| **Team chat** | Talk with *Everyone*, *My branch*, or one colleague (*Direct message*). You can **send a file** with the paperclip (picture, PDF, Word, Excel, PowerPoint, text; up to 5 MB): pictures show as a preview, other files as a tile you click to download. Files in a direct message are visible only to the two people. You can delete your own messages (the file goes with it). HR and the Super Admin can delete public messages; nobody can read someone else's direct messages. Messages are kept on the company server. |
| **Games** | Snake, 2048 and Memory match (arrow keys, W A S D, swipe or the on-screen arrows). Your best score is saved and a top-10 list is shown. Snake can be paused with Space. Only scores that are possible in the game are saved. Your company can switch games off. |
| **Reports** | Your own attendance, tasks, posture and performance, as PDF, Excel or CSV. |
| **Notifications** | Everything sent to you. Mark as read one by one or all. |
| **My profile** | Edit your name and phone, **add, change or remove your photo**, change your password, set a **nickname** (shown in the chat and on the game lists), register your face, turn on **two-step sign-in**, and **Download my data** (a JSON file of everything DEMPO holds about you). Pictures are cropped to a square and made small automatically (PNG, JPG or WebP). Your email is changed by the administrator or HR. |

**Push notifications.** On the Alerts page press *Turn on* and allow the browser question. Alerts then reach you even when the app is closed
(Chrome on Windows and Android; on iPhone only after *Add to Home Screen*).

## 3. Branch Manager

You see only your own branch. In addition to everything an employee has:

- **Live board** — every employee of the branch now: Working, Short break, No activity, Absent, On leave, Checked out, with posture and the time since the
  state began. Filter by state. *View screen* or *View webcam* asks the employee first; they must accept
  within a minute
  and every view is logged. **Office TV** opens a full-screen board for an office TV (F11 for full screen).
- **Employees** — the branch list with search (name, ID, email) and filters.
- **Attendance** — the daily table, corrections with a reason (the entry is labelled *Edited by*), and the month calendar per person.
- **Leave** — approve or reject requests of your branch, with an optional note.
- **Tasks** — create a task (title, person, due date, priority), watch the board, review work, comment.
- **Announcements** — write a message for your branch; withdraw it later.
- **Scores** — rankings by day, week or month, top performers, people below the low-performer line, branch trend.
- **Alerts** — see and **mark** alerts **as seen** of your team (inactivity, posture, score drop, camera offline, restricted area, late, overwork).
  Acknowledging records who handled it.
- **Suggestions** — written advice with the evidence behind it (for example "Hira was idle 38% on 4 of the last 5 days"). *Accept*, *Dismiss* or mark *Done*.
  *Check now* runs the rules immediately; they also run every night. Each employee also has a short **score forecast**.
- **Check-in desk** — a face check-in screen for a tablet at the door (HR and the Super Admin have it too). It greets the person ("Welcome, Hira. You are on time." / "Goodbye, Hira. You worked 8 h 5 min today.").
- **Attendance > Team** — for today, press *Check in* or *Check out* on a person's row to mark them yourself.
- **Reports** — Performance, Employee, Attendance, Tasks, Posture, Posture log and Branch comparison for a period, as PDF, Excel or CSV.

## 3b. Team Lead

A Team Lead sees only the people of the teams they lead, nobody else in the branch. HR, a Branch Manager or the Super Admin makes a team under **Teams**
(name, branch, lead, people); a Super Admin gives the person the Team Lead role first. A lead can see attendance, tasks, scores, reports and alerts of their team,
approve their leave and corrections and create tasks for them. An inactive team gives its lead no access.

## 4. HR Manager

All branches. HR has no live board (it is about people, not monitoring). HR can:

- **Employees** — add, edit, deactivate; fields: photo (the camera icon on the profile), name, email, phone, gender, birth date, **CNIC** (13 digits, stored encrypted and visible only to HR and the Super Admin), address, branch, department, position, joining date, shift, status. **Import** many people from a CSV or Excel file (a template can be downloaded; every row is checked first and nothing is saved while a row has an error).
- **Monthly salary** — a field in the employee form (Rs). Only the person, HR and the Super Admin can see it; branch managers cannot. It feeds the employee's *My Wallet*.
- **Documents** on each employee (contract, ID copy and so on): upload and download (PDF, JPG or PNG, up to 10 MB each).
- **Register faces** — see who has registered their face; reset one person's face if their look changed.
- **Accounts & access** — create **Employee** accounts, resend the activation link (or make a new temporary password), deactivate and reactivate users.
- **Shifts & holidays** — shifts per branch (start, end, grace minutes) and the holiday list per branch.
- **Attendance, Leave, Announcements, Scores, Reports, Alerts, Suggestions** as the manager, but for every branch.
- **Corrections and Roster** (Attendance page) — approve or reject correction requests and shift swaps; in *Roster* tap a day to give someone another shift or a rest day (from today on).
- **Two-step sign-in** — HR must turn it on in *My profile* (any authenticator app: Google Authenticator, Microsoft Authenticator, Authy). Keep the 8 recovery codes safe; each works once. If a person loses their phone, Users page > menu > *Turn off two-step sign-in*.
- **Data download and erase** — on an employee's profile the shield menu has *Download all data (JSON)* and *Erase personal data…*. Erase works only for a deactivated employee, asks to type the employee code, and cannot be undone: name, contact data, CNIC, photo, documents, face data, posture records, alerts and notifications are removed; attendance, leave days and scores stay under "Former employee".

## 5. Super Admin

Everything above for all branches, plus:

- **Branches** — add and edit branches (name, code, city, working days and hours, office network for check-in, check-in with a button, face or button, or face only), assign the manager, deactivate.
- **Accounts & access** — create users of any role; edit what each role may do (role permissions).
- **Cameras** — register cameras per branch, draw **seat areas** and restricted areas, see camera health, open the live view.
- **Settings** — see `ADMIN-GUIDE.md`.
- **Activity history** — who did what and when (logins, user changes, edits, views of screens), with filters.

## 5b. Calendar, recognition and the weekly summary
- **Calendar** shows one month of your shifts, meetings, leave, holidays and task due dates. Click a day for its list. Managers also see the approved
  leave of their people.
- **Recognition** is a wall of praise. Team Leads, Branch Managers, HR Managers and Super Admins press **Recognise someone**, pick a person and a
  reason and write a few words. The person is notified and sees it on their dashboard. Colleagues of the same branch can read it.
- **Weekly summary e-mail:** when the Super Admin has turned it on, managers get last week's attendance, average score, tasks and leave on Monday.
  In **Reports**, **E-mail me the weekly summary** sends it to you at once, or shows the text when e-mail is not set up.

## 6. How the score works (short)

A day's **efficiency score** (0–100) is made from four parts. The standard weights are activity 35, attendance 25, tasks 25 and posture 15; the Super Admin can change them in
*Settings > Scoring*. Standard bands: Excellent from 85, Good from 70, Needs improvement from 50, Low below that. Holidays and approved leave never
lower a score. A part with no data (for example no camera) is left out and the other weights are re-balanced. An unexplained absence does count.

## 7. Posture and activity measuring

A camera or *My webcam* looks at body position only. It never records video or sound. Per minute it keeps a small summary: posture (good, bad,
uncertain), activity (working, idle, inactive, away) and when you were at your seat. Bad posture counts only after a stable stretch, not for a
single moment. The camera cannot see your screen content. Your manager can open a live view only after you accept the request, and every
view is written to the activity history.

## 8. Quick answers

- *I cannot check in with my face.* Check light and distance (arm's length, face lit from the front). In a dim room the camera picture is brightened automatically, but if the screen says *Too dark*, turn on a light or face a window. You have 25 seconds to do the action it asks (blink, smile, turn your head or nod). If it still fails, check in manually
  (tap *Check in*, the entry is labelled "manual") or ask HR to reset your face and register again. If your branch allows face only, ask your manager to add the entry.
- *Why am I marked late?* Check-in after shift start plus the grace minutes. The exact minutes are shown.
- *Why is my score missing today?* No data yet for the day. Scores are final after the nightly run.
- *I did not get an email.* Check spam; ask HR or the admin to use the resend button in *Accounts & access*. If the company has not connected email yet, the link is not sent.
- *The page is slow the first time.* Scores are calculated when first asked; the next time it is quick.
