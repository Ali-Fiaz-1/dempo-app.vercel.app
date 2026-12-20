# DEMPO Project Complete - Final Test

**Digital Employee Management & Performance Optimization**
Final delivery for client testing. Date: 19 December 2026.

App: https://dempo-app.vercel.app

Demo sign-in: the login page has four one-click buttons: **Super Admin**, **HR Manager**, **Manager** and **Employee**. The Manager button signs in as the Lahore Branch Manager.

## 1. Project status

- **All planned features are built and live** on the test site.
- **Four standard roles:** Employee, Branch Manager, HR Manager, Super Admin. Each sees only what its role allows. The Super Admin can also create new roles.
- **26 pages** in the menu plus the assistant, search and top bar.
- **Automatic checks:** the backend tests, the office AI program tests, the app tests and the code checks all passed at the last run.
- **Needs a real office check by the client:** the real IP camera link, a face check-in on the door tablet, microphone and voice of the assistant, e-mail and phone push notices (see Section 5).

## 2. Highlighted features (quick list)

1. **Sign-in and security** - password, two-step sign-in, monitoring notice
2. **Dashboard** - the day at a glance
3. **Attendance** - check in and out, team, records, corrections, roster
4. **Face check-in** - on the page and on the door desk
5. **Check-in desk** - door tablet screen
6. **Register faces** - HR control of face data
7. **Live board** - who is working right now
8. **Screen and webcam view** - manager asks, employee accepts
9. **My webcam** - posture and activity from your own computer
10. **Cameras** - office cameras, health and seat areas
11. **Alerts** - warnings raised by the system
12. **Office TV** - full-screen board for a wall TV
13. **Scores** - daily efficiency score
14. **Suggestions** - rule-based advice for managers
15. **Leave** - balance, requests, approval
16. **Shifts & holidays** - hours, holiday calendar, leave days
17. **Tasks** - four-column board
18. **My Wallet** - salary estimate for the month
19. **Reports** - tables with PDF, Excel and CSV
20. **Employees** - list, profiles, documents, import
21. **Branches** - company branches
22. **Accounts & access** - accounts and role permissions
23. **Team chat** - everyone, branch or one person
24. **Games** - Snake, 2048, Memory match with leaderboard
25. **Announcements** - company notice board
26. **Notifications** - everything sent to you
27. **My profile** - photo, details, password, face, data download
28. **Settings** - nine setup tabs
29. **Activity history** - who did what and when
30. **DEMPO assistant** - voice and text guide
31. **Top bar tools** - search, theme, menu, install app

---

## 3. Feature by feature

### Feature 1: Sign-in and security
- **What it does:** Safe sign-in for every role. Accounts are made by the administrator, so nobody can register themselves.
- **How to use:** Open the link from the e-mail (it works once, for 48 hours), set a password (8 or more characters with a capital letter, a small letter and a number) and sign in. Accept the monitoring notice the first time. Tick **Remember me** to stay signed in for 30 days (otherwise 7 days).
- **Extra:** Two-step sign-in with a 6-digit code from an authenticator app, plus recovery codes. Forgot your password? Press **Forgot password?** on the login page. The reset link works once, for 30 minutes. After 5 wrong tries the account is locked for 15 minutes.
- **Who:** Everyone.

### Feature 2: Dashboard
- **What it does:** First page after sign-in. Shows a short summary of today with a welcome banner and quick-start tiles.
- **How to use:** Employee sees their own day (Today card, score, tasks, "Expected next week"). Managers see team numbers: present, late, absent, alerts. Click any card to open its page. The **What do you want to do?** tiles are quick buttons for the most common jobs, including **Ask the helper**.
- **Who:** Everyone, content changes by role.

### Feature 3: Attendance
- **What it does:** Check in and out, see who is at work, fix mistakes. Tabs: My day, Team, Records, Corrections, Roster.
- **How to use:**
  - Employee: press **Check in** on arrival and **Check out** on leaving. Badges show late minutes, worked time and breaks.
  - Wrong time? **Corrections** tab, then **Ask for a correction**. The manager approves or rejects.
  - **Roster** tab shows the week plan and lets you ask a colleague to swap a day.
  - Managers and HR: **Team** shows who is in today (choose a date and branch). **Records** lets you filter by dates and status and correct an entry (a reason of at least 3 letters is needed). They also plan the **Roster**: a shift, a Rest day, or back to the usual shift, and they approve swaps.
  - Good to know: correction requests cover the last 14 days. If a branch limits check-in to the office network, you can only check in from the office Wi-Fi.
- **Who:** All roles. Team and Records for managers, HR and Super Admin.

### Feature 4: Face check-in
- **What it does:** Check in with your face instead of a button. No photo or video is stored, only a number code.
- **How to use:** Register once on **My profile**, "Face check-in" card, press **Register my face**, then Start, and do the small action asked (blink, turn head, smile, nod). Afterwards use **Check in with face** on Attendance.
- **Good to know:** this works only if the branch check-in method is "Face or button" or "Face only" (set on the Branches page). With "Button only" the face buttons do not appear.
- **Who:** Everyone with attendance.

### Feature 5: Check-in desk (door screen)
- **What it does:** A screen for a door tablet or office computer. People step in front of the camera and are checked in, or out if already in.
- **How to use:** Open **Check-in desk**, press **Start**, follow the instruction on screen. It shows "Welcome <name>" or "Goodbye <name>" with the time. At a Branch Manager's desk it knows only people of that branch. At an HR Manager or Super Admin desk it knows people of all branches.
- **Who:** Branch Manager, HR Manager, Super Admin.

### Feature 6: Register faces
- **What it does:** Shows who has registered a face, and lets HR reset a face that was lost or has changed.
- **How to use:** Open **Register faces**. Use the chips **All**, **Registered** and **Not registered** to see who still needs to register. HR and Super Admin can press the reset icon ("Reset face") on a registered person's row and confirm. The person then registers again from My profile.
- **Who:** Branch Managers see their own branch and can only look. HR and Super Admin see all branches and can reset.

### Feature 7: Live board
- **What it does:** Shows every allowed employee right now: Working, Short break, No activity, Checked in, Absent, On leave and more. Refreshes by itself every 10 seconds.
- **How to use:** Use the chips to filter by state, type a name or code to search. Each row shows state, bad posture, time in state, in and out times. If the branch has door areas, "Inside now" shows the door count.
- **Who:** Branch Manager and Super Admin.

### Feature 8: Screen and webcam view
- **What it does:** A manager can ask to watch an employee's screen or webcam live. Nothing starts until the employee accepts. Nothing is recorded. Every view is written to Activity history.
- **How to use:** Manager: Live board, eye icon on the row, then **View screen** or **View webcam**. Employee: a bar appears at the top, press **Accept** or **Decline**. Press **Stop viewing** to end. The employee has 60 seconds to answer, a red bar says "You are being viewed", and the employee can stop it at any time. View screen works on a computer, not on a phone or tablet.
- **Who:** Branch Manager and Super Admin ask. The employee answers.

### Feature 9: My webcam
- **What it does:** Uses the computer's own camera to check posture and activity when there is no office camera. The picture stays on your computer. Only a short result is sent each minute.
- **How to use:** Open **My webcam**, press **Start**, allow the camera. The line says "You are at your desk" or "No one in front of the camera". Press Stop to end.
- **Who:** Employee and Super Admin.

### Feature 10: Cameras (live and security cameras)
- **What it does:** Lists office cameras with health (Online, Degraded, Offline), shows seat areas, and opens a **Live view** (every live view is logged). Supports IP cameras (rtsp link) and test video.
- **How to use:**
  - Branch Manager: can look. Use **Refresh**, **Areas** (view only) and **Live view** for the cameras of the own branch.
  - Super Admin only: **Add camera**, choose branch and type, enter the camera link, use **Connection test** from the card menu, edit or delete a camera.
  - Super Admin only, **Areas**: get a picture from the camera, press **Draw a new area**, click the corners, **Finish**. Choose type: Seat (one employee), Entry / exit (door count) or Restricted area.
  - Seat areas link a camera to a person so posture and activity can be checked.
- **Who:** Branch Manager (own branch, view only) and Super Admin (all branches, full control).

### Feature 11: Alerts
- **What it does:** Warnings raised by the system: inactivity, bad posture, score drop, camera problem, restricted area, late arrival, face problem, overwork. Each has a severity: Critical, High, Medium, Low.
- **How to use:** Open **Alerts**, filter, then press **Mark as seen**. Managers can press "Only <name>" to see one person. Critical alerts can also be e-mailed (Settings, needs the company e-mail to be set up). The **Browser notifications** card on this page turns pop-up alerts on or off for this browser. Filters: Type, Severity, All / Open / Done and date.
- **Who:** All roles. Employees see only their own three kinds (Inactivity, Bad posture, Overwork).

### Feature 12: Office TV
- **What it does:** A full-screen board for a wall TV. Shows counts (Working, Short break, No activity, Absent, On leave), top performers, people needing attention and open alerts. Changes panel every 15 seconds.
- **How to use:** Open **Office TV**, press F11 for true full screen, press X to go back.
- **Who:** Branch Manager and Super Admin.

### Feature 13: Scores
- **What it does:** Daily efficiency score from 0 to 100, made from Attendance, Active time, Posture and Tasks. Updates every minute during the shift and becomes Final when closed.
- **How to use:** Employee sees **My score** with each part, its weight and points, plus Goal this month and Average of the last 30 days. Managers choose Day, Week or Month and use three tabs: **Rankings** (top performer, average, low performers, score bands, Top 10 and Bottom 10), **Daily scores** and **Goal progress**. HR and Super Admin also see a **Branch scores** card.
- **Who:** All roles.

### Feature 14: Suggestions
- **What it does:** Short advice for managers from fixed rules and real numbers. Nothing changes by itself.
- **How to use:** Read the advice, then **Accept**, **Dismiss** or **Mark done**. **Check now** applies the rules again. Filters: New, Accepted, Done, Dismissed, All. Employees see only the "Expected next week" card on their dashboard.
- **Who:** Branch Manager, HR Manager, Super Admin.

### Feature 15: Leave
- **What it does:** Shows leave balance (Annual, Sick, Casual), lets you ask for time off, and lets managers approve.
- **How to use:** Press **Request leave**, choose Type and Dates, add a reason, **Send request**. Managers press Approve or Reject (a reason is required to reject). You cannot decide your own request. Use the chips All, Pending, Approved, Rejected, Cancelled and **Cancel request** to withdraw. The employee gets a notice.
- **Who:** All roles. Managers see their branch, HR and Super Admin see all.

### Feature 16: Shifts & holidays
- **What it does:** Sets working hours, the holiday calendar and yearly leave days. Three tabs: Shifts, Holidays, Leave days.
- **How to use:** Add a shift with start, end and grace minutes. Add holidays by date. Set leave days per type.
- **Who:** HR Manager and Super Admin.

### Feature 17: Tasks
- **What it does:** A board with four columns: To do, In progress, In review, Done. Shows open and overdue counts and a month strip.
- **How to use:** Branch Managers and the Super Admin create and assign tasks with a due date and a priority. Employees move their own tasks to In progress and In review. Only the manager moves a task from In review to Done, or sends it back. Overdue work is counted at the top.
- **Who:** All roles can open it. HR Managers can look at all branches but cannot create or move tasks.

### Feature 18: My Wallet
- **What it does:** Shows your salary, attendance days and tasks for a month, with an estimated take-home amount in Rs. It is an estimate, not a payslip.
- **How to use:** Use the arrows to change month, **This month** to return. It shows monthly salary, days present, absent days, late days, leave days, your tasks, and the estimated take-home. Only absent days are deducted.
- **Who:** Everyone with an employee record.

### Feature 19: Reports
- **What it does:** Tables about performance, employees, attendance, tasks, posture, branches and timesheets.
- **How to use:** Pick a report (Performance, Employee, Attendance, Tasks, Posture, Posture log, Branches or Timesheet), choose the dates (default last 30 days, at most 3 months), then save as **PDF**, **Excel** or **CSV**. The screen shows the first 200 rows and the saved file holds all rows. HR and Super Admin can choose a branch.
- **Who:** All roles. Employees see only themselves, managers their branch, HR and Super Admin all.

### Feature 20: Employees
- **What it does:** The list of everyone in the company. Search, filter, open a profile, add, edit, keep documents.
- **How to use:**
  - **Add employee** with name, e-mail, branch, salary, CNIC and more.
  - **Import** many people from a sample file (.csv or .xlsx, up to 1000 rows), with a check before saving. A tick box can also create accounts and e-mail set-password links.
  - **Documents** tab to upload PDF, JPG or PNG files (10 MB each).
  - Profile has a photo, **Download all data (JSON)** and **Erase personal data**. Erase works only for a person who is Inactive, needs the employee code typed in, cannot be undone, and keeps the attendance numbers under "Former employee".
  - Salary is visible only to HR, Super Admin and the person. A Branch Manager sees the CNIC hidden.
  - Deactivate a person by setting Status to Inactive.
- **Who:** Managers can look. HR and Super Admin can change.

### Feature 21: Branches
- **What it does:** Company branches as cards with number of employees, departments, manager and hours.
- **How to use:** Super Admin adds, edits, activates or deactivates a branch. Each branch has a **Check-in method** (Button only, Face or button, Face only) and an optional **Office network** limit. A Branch Manager sees only the own branch.
- **Who:** Managers and HR can view. Super Admin changes.

### Feature 22: Accounts & access
- **What it does:** Lists accounts that can sign in. Controls what each role may do.
- **How to use:** **Add account** (the person gets an e-mail to set a password), resend that e-mail, edit, deactivate or reactivate an account. Only the Super Admin can turn off a person's two-step sign-in (for example if they lost their phone). The Super Admin also has the **Roles & what they can do** tab: switch permissions on or off, choose All branches, Own branch or Own records, and create a new role.
- **Who:** HR Manager (Employee accounts only, cannot turn off two-step sign-in) and Super Admin (all roles).

### Feature 23: Team chat
- **What it does:** Plain-text chat with Everyone, My branch, or one colleague. Kept on the company server.
- **How to use:** Choose a chip, type, send. For a direct message press **Direct message** and search the name. A nickname set in My profile shows here. Messages are up to 1000 letters. HR and Super Admin can delete any message in Everyone and My branch (this is logged). Direct messages are private to the two people.
- **Who:** All roles.

### Feature 24: Games
- **What it does:** Short break games with a company leaderboard: Snake, 2048, Memory match. Best score is saved, and a Top 10 uses nicknames. A score of 0 is not saved.
- **How to use:** Choose a game with the chips, press Start, play with arrow keys, W A S D, swipe or on-screen arrows.
- **Who:** All roles.

### Feature 25: Announcements
- **What it does:** Company notice board. News can be for everyone, one branch or one role, and can hide itself on a date.
- **How to use:** Everyone reads. Branch Managers, HR and Super Admin publish with **New announcement** (title, message, audience, and an optional **Hide after** date up to one year ahead). Only HR and Super Admin can choose **Everyone**. A Branch Manager chooses **A branch** (their own) or **A role** in that branch. To take news down, switch on **Manage** and press **Withdraw**. There is no edit button: withdraw and publish again.
- **Who:** All roles read.

### Feature 26: Notifications
- **What it does:** One place for every alert, reminder and update sent to you. The bell on the top bar shows unread count.
- **How to use:** Filter with All, Unread, Alerts, Reminders. Click an item to open its page. Use **Mark all as read** to clear the bell.
- **Who:** All roles.

### Feature 27: My profile
- **What it does:** Your own account page.
- **How to use:**
  - **Edit details:** name, mobile number, nickname.
  - **Photo:** Add, Change or Remove (PNG, JPG, WebP).
  - **Change password:** other devices are signed out.
  - **Face check-in:** Register my face.
  - **Two-step sign-in:** Turn on with an authenticator app, save recovery codes.
  - **Download my data:** saves a file of what is held about you.
  - **Sign out.**
- **Who:** Everyone.

### Feature 28: Settings
- **What it does:** Setup centre for the whole company. Nine tabs:
  1. **Setup** - checklist with progress bar
  2. **Company** - name, address, contact
  3. **Branding** - logo and 8 brand colours
  4. **Scoring** - four weights (must total 100%), levels, **Apply from date**, **Reset to default**, Rule history, and **Work out again** for old days (up to 3 months)
  5. **Camera rules** - posture and movement limits (neck forward, body lean, shoulder tilt, movement, short break and no-activity minutes) for chosen departments and positions
  6. **Alerts** - inactivity, posture, score drop, overwork, e-mail critical alerts
  7. **Other systems** - webhooks with a signing secret (shown once) and a test button
  8. **Data & privacy** - how long detailed data is kept (30 to 1095 days), monitoring notice text
  9. **System status** - database, jobs, services and recent errors
- **Who:** Super Admin only.

### Feature 29: Activity history
- **What it does:** Read-only list of who did what and when: sign-ins, user changes, edits, screen and webcam views, camera views.
- **How to use:** Open **Activity history**, type an action name such as login_failed in the filter, and move between pages of 25.
- **Who:** Super Admin only.

### Feature 30: DEMPO assistant (free, no key needed)
- **What it does:** A guide that knows the whole app. Ask in plain English, Urdu or Roman Urdu and it tells you the steps for your role. It can speak and listen, in Short or Detailed answers. It asks you to confirm before it does anything for you.
- **How to use:** Press the headset icon. Type or press the microphone. Try "How do I request leave?" or "What can I do here?". Hands-free mode lets you talk and say "stop" to interrupt. The chat stays when you change page.
- **Note:** It works from the built-in manual. An optional AI key (Gemini, which has a free tier, or Claude) can be added later for smarter answers.
- **Who:** All roles.

### Feature 31: Top bar tools
- **What it does:** Helpers on every page.
- **How to use:**
  - **Search (Ctrl+K)** finds pages and people (type 2 or more letters of a name) and has actions such as switch theme and Sign out.
  - **Assistant** icon opens the DEMPO assistant.
  - **Branch chip** shows your branch (or All branches).
  - **Theme** icon (sun or moon) switches light and dark. **Same as device** is in the account menu.
  - **Bell** opens notifications.
  - **Account menu** (your picture): My profile, theme choices, Sign out.
  - **Menu** can be collapsed on a computer. On a phone a bottom bar with **More** is used.
  - **Install app:** in Chrome or Edge use the install option. On iPhone use Safari, Share, Add to Home Screen.
  - Looks good on desktop, laptop, tablet and phone.
- **Who:** Everyone.

---

## 4. Test plan for the client (one quick run per role)

**Employee** (button "Employee" on login)
1. Check in, then check out (Attendance).
2. Ask for leave (Leave) and ask for a correction (Attendance, Corrections).
3. Open Scores, My Wallet, Tasks, Alerts, Reports and save a PDF.
4. Change the profile photo and nickname (My profile).
5. Send a message in Team chat, play one game.
6. Ask the assistant "How do I request leave?".

**Branch Manager** (button "Manager", Lahore)
1. Open Live board, filter a state, press the eye icon and ask to view a screen.
2. Approve a leave and a correction. Create and assign a task.
3. Publish an announcement for the branch.
4. Open Office TV and the Check-in desk.
5. Read Suggestions and Alerts.
6. On Cameras, check the health and open a Live view (Branch Manager can look, only the Super Admin can add or draw).

**HR Manager**
1. Add an employee and upload a document. Try Import with the sample file.
2. Add an account. Open Shifts & holidays. Open Register faces.
3. Run a Reports file in Excel.

**Super Admin**
1. Open Settings and check all nine tabs. Change scoring and press Save.
2. Open Cameras, Add camera, draw a seat area.
3. Open Accounts & access, Roles & what they can do.
4. Open Activity history and see the actions above listed.

## 5. What the client must check on real devices

These cannot be fully proved on a test computer. Please check them in the office:
- **Real IP camera:** add the real rtsp link, run Connection test, draw seat areas, and watch the Live board change.
- **Face check-in:** register a face in normal office light, then check in at the door desk.
- **Assistant voice:** microphone, voice and hands-free mode in Chrome.
- **E-mail and phone push notices:** need the company mail and push settings to be switched on.
- **AI accuracy:** posture and movement results should be reviewed with real office footage.

## 6. Privacy and safety points

- Face check-in stores only a number code, never a photo or video.
- Screen and webcam view needs the employee's Accept, is never recorded, and is logged.
- My webcam keeps the picture on the computer.
- Each role sees only the data its permissions allow (the Super Admin can change permissions).
- Detailed posture records, old Activity history entries and notifications already read are removed after the period set in Settings. Daily totals, attendance, leave, scores, tasks and employee records are kept.
- Employees can download their own data at any time.

## 7. Known limits

- The assistant is a built-in guide until a Gemini key is added.
- Screens are in English. The assistant also understands Urdu and Roman Urdu. Urdu screens are possible later.
- My Wallet is an estimate, not a payslip.
- On the test site the five-minute checks (time-based alerts) run when someone has the app open, once every 5 minutes. On the office server they run by themselves, day and night.
