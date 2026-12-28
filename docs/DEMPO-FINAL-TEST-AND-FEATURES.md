# DEMPO Project Complete - Final Test

**Digital Employee Management & Performance Optimization**
Final delivery for client testing. Date: 29 December 2026.

App: https://dempo-app.vercel.app

Demo sign-in: the login page has four one-click buttons: **Super Admin**, **HR Manager**, **Manager** and **Employee**. The Manager button signs in as the Lahore Branch Manager.

## 1. Project status

- **The features in this document are built and live** on the test site.
- **Five roles:** Employee, Team Lead, Branch Manager, HR Manager and Super Admin. Each sees only what its role allows. The Super Admin can also create new roles.
- **30 pages** plus the assistant, search and top bar.
- **New since 19 December:** Team Lead role and Teams, Meetings, Calendar, Recognition, weekly summary e-mail, files in chat, activation link with Google Authenticator, a new menu and dashboard layout, a games switch, better phone screens, a smarter assistant and faster pages.
- **Automatic checks:** the backend tests, the office AI program tests, the app tests and the code checks passed at their last run.
- **Still to be checked in your office:** the real IP camera, face check-in at the door, the assistant's microphone, e-mail and phone notices (Section 5).
- **Not reliable yet:** telling "working" from "idle" by camera (Section 7).

---

## 2. All features (quick list)

1. **Sign-in and security** - Safe sign-in for every role
2. **Dashboard** - First page after sign-in
3. **Calendar** - One month of your own shifts, meetings, leave, holidays and task dates
4. **Attendance** - Check in and out, see who is at work, fix mistakes
5. **Face check-in** - Check in with your face instead of a button
6. **Check-in desk (door screen)** - A screen for a door tablet or office computer
7. **Register faces** - Shows who has registered a face, and lets HR reset a face that was lost or has changed
8. **Live board** - Shows every allowed employee right now: Working, Short break, No activity, Checked in, Absent, On leave and more
9. **Screen and webcam view** - A manager can ask to watch an employee's screen or webcam live
10. **My webcam** - Uses the computer's own camera to check posture and activity when there is no office camera
11. **Cameras (live and security cameras)** - Lists office cameras with health (Online, Degraded, Offline), shows seat areas, and opens a **Live view** (every live view is logged)
12. **Alerts** - Warnings raised by the system: inactivity, bad posture, score drop, camera problem, restricted area, late arrival, face problem, overwork
13. **Office TV** - A full-screen board for a wall TV
14. **Scores** - Daily efficiency score from 0 to 100, made from Attendance, Active time, Posture and Tasks
15. **Suggestions** - Short advice for managers from fixed rules and real numbers
16. **Leave** - Shows leave balance (Annual, Sick, Casual), lets you ask for time off, and lets managers approve
17. **Shifts & holidays** - Sets working hours, the holiday calendar and yearly leave days
18. **Tasks** - A board with four columns: To do, In progress, In review, Done
19. **Meetings** - Call and answer meetings that use a Google Meet or Zoom link
20. **My Wallet** - Shows your salary, attendance days and tasks for a month, with an estimated take-home amount in Rs
21. **Reports** - Tables about performance, employees, attendance, tasks, posture, branches and timesheets, and a **weekly summary e-mail** for managers
22. **Employees** - The list of everyone in the company
23. **Teams** - Groups people under one Team Lead, who then sees and guides only those people
24. **Branches** - Company branches as cards with number of employees, departments, manager and hours
25. **Accounts & access** - Lists accounts that can sign in
26. **Team chat** - Chat with Everyone, My branch, or one colleague, with text and files
27. **Games** - Short break games with a company leaderboard: Snake, 2048, Memory match
28. **Recognition** - Managers praise good work, and the person sees it
29. **Announcements** - Company notice board
30. **Notifications** - One place for every alert, reminder and update sent to you
31. **My profile** - Your own account page
32. **Settings** - Setup centre for the whole company
33. **Activity history** - Read-only list of who did what and when: sign-ins, user changes, edits, screen and webcam views, camera views
34. **DEMPO assistant** - A guide to the whole app
35. **Top bar tools** - Helpers on every page

---

## 3. Feature by feature

### Feature 1: Sign-in and security
- **What it does:** Safe sign-in for every role. Accounts are made by the administrator, so nobody can register themselves.
- **How to use:** The administrator creates your account and gives you a temporary password. You also get an e-mail with an activation link. Within **24 hours** open it (it works once, and only for your e-mail address), enter the temporary password, choose your own password (8 or more characters with a capital letter, a small letter and a number), then scan the picture with **Google Authenticator** and type the 6-digit code. Save your 8 recovery codes. Later sign-ins ask for your password and a code. Accept the monitoring notice the first time.
- **Extra:** Tick **Remember me** to stay signed in for 30 days (otherwise 7 days). **Forgot password?** sends a link that works once, for 30 minutes. After 5 wrong tries the account is locked for 15 minutes. The demo buttons on the test site sign in without a code.
- **Who:** Everyone.

### Feature 2: Dashboard
- **What it does:** First page after sign-in.
- **How to use:** Employees see **My Efficiency, My Attendance, My Tasks** and **Past Performance**, today's check-in, task progress, leave left, announcements and any recognition. Managers, HR and the Super Admin see the branch name, four numbers (employees, present today, average efficiency, tasks completed) and four boxes: Attendance Overview, Efficiency Trend, Low Performers and Recent Activities.
- **Who:** Everyone, content changes by role.

### Feature 3: Calendar
- **What it does:** One month of your own shifts, meetings, leave, holidays and task dates.
- **How to use:** Coloured dots mark the days. Click a day to see its list and click an item to open it. Managers and HR also see the approved leave of their people.
- **Who:** Everyone.

### Feature 4: Attendance
- **What it does:** Check in and out, see who is at work, fix mistakes. Tabs: My day, Team, Records, Corrections, Roster.
- **How to use:**
  - Employee: press **Check in** on arrival and **Check out** on leaving. Badges show late minutes, worked time and breaks.
  - Wrong time? **Corrections** tab, then **Ask for a correction**. The manager approves or rejects.
  - **Roster** tab shows the week plan and lets you ask a colleague to swap a day.
  - Managers and HR: **Team** shows who is in today (choose a date and branch). **Records** lets you filter by dates and status and correct an entry (a reason of at least 3 letters is needed). They also plan the **Roster**: a shift, a Rest day, or back to the usual shift, and they approve swaps.
  - Good to know: correction requests cover the last 14 days. If a branch limits check-in to the office network, you can only check in from the office Wi-Fi.
- **Who:** All roles. Team and Records for Team Leads, managers, HR and Super Admin.

### Feature 5: Face check-in
- **What it does:** Check in with your face instead of a button. No photo or video is stored, only a number code.
- **How to use:** Register once on **My profile**, "Face check-in" card, press **Register my face**, then Start, and do the small action asked (blink, turn head, smile, nod). Afterwards use **Check in with face** on Attendance.
- **Good to know:** this works only if the branch check-in method is "Face or button" or "Face only" (set on the Branches page). With "Button only" the face buttons do not appear.
- **Who:** Everyone with attendance.

### Feature 6: Check-in desk (door screen)
- **What it does:** A screen for a door tablet or office computer. People step in front of the camera and are checked in, or out if already in.
- **How to use:** Open **Check-in desk**, press **Start**, follow the instruction on screen. It shows "Welcome <name>" or "Goodbye <name>" with the time. At a Branch Manager's desk it knows only people of that branch. At an HR Manager or Super Admin desk it knows people of all branches.
- **Who:** Branch Manager, HR Manager, Super Admin.

### Feature 7: Register faces
- **What it does:** Shows who has registered a face, and lets HR reset a face that was lost or has changed.
- **How to use:** Open **Register faces**. Use the chips **All**, **Registered** and **Not registered** to see who still needs to register. HR and Super Admin can press the reset icon ("Reset face") on a registered person's row and confirm. The person then registers again from My profile.
- **Who:** Team Leads and Branch Managers can only look, at their own people. HR and Super Admin see all branches and can reset.

### Feature 8: Live board
- **What it does:** Shows every allowed employee right now: Working, Short break, No activity, Checked in, Absent, On leave and more. Refreshes by itself every 10 seconds.
- **How to use:** Use the chips to filter by state, type a name or code to search. Each row shows state, bad posture, time in state, in and out times. If the branch has door areas, "Inside now" shows the door count.
- **Who:** Team Lead (their teams), Branch Manager and Super Admin.

### Feature 9: Screen and webcam view
- **What it does:** A manager can ask to watch an employee's screen or webcam live. Nothing starts until the employee accepts. Nothing is recorded. Every view is written to Activity history.
- **How to use:** Manager: Live board, eye icon on the row, then **View screen** or **View webcam**. Employee: a bar appears at the top, press **Accept** or **Decline**. Press **Stop viewing** to end. The employee has 60 seconds to answer, a red bar says "You are being viewed", and the employee can stop it at any time. View screen works on a computer, not on a phone or tablet.
- **Who:** Team Lead, Branch Manager and Super Admin ask. The employee answers.

### Feature 10: My webcam
- **What it does:** Uses the computer's own camera to check posture and activity when there is no office camera. The picture stays on your computer. Only a short result is sent each minute.
- **How to use:** Open **My webcam**, press **Start**, allow the camera. The line says "You are at your desk" or "No one in front of the camera". Press Stop to end.
- **Who:** Employee and Super Admin.

### Feature 11: Cameras (live and security cameras)
- **What it does:** Lists office cameras with health (Online, Degraded, Offline), shows seat areas, and opens a **Live view** (every live view is logged). Supports IP cameras (rtsp link) and test video.
- **How to use:**
  - Branch Manager: can look. Use **Refresh**, **Areas** (view only) and **Live view** for the cameras of the own branch.
  - Super Admin only: **Add camera**, choose branch and type, enter the camera link, use **Connection test** from the card menu, edit or delete a camera.
  - Super Admin only, **Areas**: get a picture from the camera, press **Draw a new area**, click the corners, **Finish**. Choose type: Seat (one employee), Entry / exit (door count) or Restricted area.
  - Seat areas link a camera to a person so posture and activity can be checked.
- **Who:** Branch Manager (own branch, view only) and Super Admin (all branches, full control).

### Feature 12: Alerts
- **What it does:** Warnings raised by the system: inactivity, bad posture, score drop, camera problem, restricted area, late arrival, face problem, overwork. Each has a severity: Critical, High, Medium, Low.
- **How to use:** Open **Alerts**, filter, then press **Mark as seen**. Managers can press "Only <name>" to see one person. Critical alerts can also be e-mailed (Settings, needs the company e-mail to be set up). The **Browser notifications** card on this page turns pop-up alerts on or off for this browser. Filters: Type, Severity, All / Open / Done and date.
- **Who:** All roles. Employees see only their own three kinds (Inactivity, Bad posture, Overwork).

### Feature 13: Office TV
- **What it does:** A full-screen board for a wall TV. Shows counts (Working, Short break, No activity, Absent, On leave), top performers, people needing attention and open alerts. Changes panel every 15 seconds.
- **How to use:** Open **Office TV**, press F11 for true full screen, press X to go back.
- **Who:** Team Lead, Branch Manager and Super Admin.

### Feature 14: Scores
- **What it does:** Daily efficiency score from 0 to 100, made from Attendance, Active time, Posture and Tasks. Updates every minute during the shift and becomes Final when closed.
- **How to use:** Employee sees **My score** with each part, its weight and points, plus Goal this month and Average of the last 30 days. Managers choose Day, Week or Month and use three tabs: **Rankings** (top performer, average, low performers, score bands, Top 10 and Bottom 10), **Daily scores** and **Goal progress**. HR and Super Admin also see a **Branch scores** card.
- **Who:** All roles.

### Feature 15: Suggestions
- **What it does:** Short advice for managers from fixed rules and real numbers. Nothing changes by itself.
- **How to use:** Read the advice, then **Accept**, **Dismiss** or **Mark done**. **Check now** applies the rules again. Filters: New, Accepted, Done, Dismissed, All. Employees see only the "Expected next week" card on their dashboard.
- **Who:** Branch Manager, HR Manager, Super Admin.

### Feature 16: Leave
- **What it does:** Shows leave balance (Annual, Sick, Casual), lets you ask for time off, and lets managers approve.
- **How to use:** Press **Request leave**, choose Type and Dates, add a reason, **Send request**. Managers press Approve or Reject (a reason is required to reject). You cannot decide your own request. Use the chips All, Pending, Approved, Rejected, Cancelled and **Cancel request** to withdraw. The employee gets a notice.
- **Who:** All roles. Managers see their branch, HR and Super Admin see all.

### Feature 17: Shifts & holidays
- **What it does:** Sets working hours, the holiday calendar and yearly leave days. Three tabs: Shifts, Holidays, Leave days.
- **How to use:** Add a shift with start, end and grace minutes. Add holidays by date. Set leave days per type.
- **Who:** HR Manager and Super Admin.

### Feature 18: Tasks
- **What it does:** A board with four columns: To do, In progress, In review, Done. Shows open and overdue counts and a month strip.
- **How to use:** Team Leads, Branch Managers and the Super Admin create and assign tasks with a due date and a priority. Employees move their own tasks to In progress and In review. Only the manager moves a task from In review to Done, or sends it back. Overdue work is counted at the top.
- **Who:** All roles can open it. HR Managers can look at all branches but cannot create or move tasks.

### Feature 19: Meetings
- **What it does:** Call and answer meetings that use a Google Meet or Zoom link. DEMPO does not run the video call itself.
- **How to use:** Press **New meeting**, choose a department, a team, a group or one person, set the date, time and length and paste the link. Invited people **Accept** or **Decline**, get a reminder 15 minutes before, and press **Join**. Moving a meeting asks everyone to answer again.
- **Who:** Everyone answers. Team Leads, Branch Managers, HR and Super Admin create.

### Feature 20: My Wallet
- **What it does:** Shows your salary, attendance days and tasks for a month, with an estimated take-home amount in Rs. It is an estimate, not a payslip.
- **How to use:** Use the arrows to change month, **This month** to return. It shows monthly salary, days present, absent days, late days, leave days, your tasks, and the estimated take-home. Only absent days are deducted.
- **Who:** Everyone with an employee record.

### Feature 21: Reports
- **What it does:** Tables about performance, employees, attendance, tasks, posture, branches and timesheets, and a **weekly summary e-mail** for managers.
- **How to use:** Pick a report (Performance, Employee, Attendance, Tasks, Posture, Posture log, Branches or Timesheet), choose the dates (default last 30 days, at most 3 months), then save as **PDF**, **Excel** or **CSV**. The screen shows the first 200 rows and the saved file holds all rows. HR and Super Admin can choose a branch.
- **Who:** All roles. Employees see only themselves, team leads their teams, managers their branch, HR and Super Admin all.
- **Weekly summary:** when the Super Admin switches it on (Settings, Company tab), managers and team leads get last week's attendance, average score, tasks and leave on Monday. **E-mail me the weekly summary** on the Reports page sends it at once, or shows the text when e-mail is not set up. The company mail settings must be added before any e-mail goes out.
### Feature 22: Employees
- **What it does:** The list of everyone in the company. Search, filter, open a profile, add, edit, keep documents.
- **How to use:**
  - **Add employee** with name, e-mail, branch, salary, CNIC and more.
  - **Import** many people from a sample file (.csv or .xlsx, up to 1000 rows), with a check before saving. A tick box can also create accounts and e-mail set-password links.
  - **Documents** tab to upload PDF, JPG or PNG files (10 MB each).
  - Profile has a photo, **Download all data (JSON)** and **Erase personal data**. Erase works only for a person who is Inactive, needs the employee code typed in, cannot be undone, and keeps the attendance numbers under "Former employee".
  - Salary is visible only to HR, Super Admin and the person. A Branch Manager sees the CNIC hidden.
  - Deactivate a person by setting Status to Inactive.
- **Who:** Managers can look. HR and Super Admin can change.

### Feature 23: Teams
- **What it does:** Groups people under one Team Lead, who then sees and guides only those people.
- **How to use:** Press **New team**, name it, choose the branch, the lead and the people. A Super Admin gives the lead the Team Lead role first. An inactive team gives its lead no access.
- **Who:** Branch Manager (own branch), HR and Super Admin manage. A Team Lead can view.

### Feature 24: Branches
- **What it does:** Company branches as cards with number of employees, departments, manager and hours.
- **How to use:** Super Admin adds, edits, activates or deactivates a branch. Each branch has a **Check-in method** (Button only, Face or button, Face only) and an optional **Office network** limit. A Branch Manager sees only the own branch.
- **Who:** Managers and HR can view. Super Admin changes.

### Feature 25: Accounts & access
- **What it does:** Lists accounts that can sign in. Controls what each role may do.
- **How to use:** **Add account**: fill in the details and press **Create & invite**. DEMPO shows a temporary password once; give it to the person yourself. They also get the activation link (24 hours). You can resend it, edit, deactivate or reactivate an account. Only the Super Admin can turn off a person's two-step sign-in. The Super Admin also has **Roles & what they can do**: switch permissions, choose which records a role sees, and create a new role.
- **Who:** HR Manager (Employee accounts only, cannot turn off two-step sign-in) and Super Admin (all roles).

### Feature 26: Team chat
- **What it does:** Chat with Everyone, My branch, or one colleague, with text and files.
- **How to use:** Choose a chip, type, send. For a direct message press **Direct message** and search the name. Press the paperclip to send a picture, PDF, Word, Excel, PowerPoint or text file (up to 5 MB). A nickname set in My profile shows here. Messages are up to 1000 letters. HR and Super Admin can delete any message in Everyone and My branch (this is logged). Direct messages are private to the two people.
- **Who:** All roles.

### Feature 27: Games
- **What it does:** Short break games with a company leaderboard: Snake, 2048, Memory match. The Super Admin can switch games off for the company (Settings, Company tab).
- **How to use:** Choose a game with the chips, press Start, play with arrow keys, W A S D, swipe or on-screen arrows.
- **Who:** All roles.

### Feature 28: Recognition
- **What it does:** Managers praise good work, and the person sees it.
- **How to use:** Press **Recognise someone**, choose the person and what it is for, write a few words and send. The person gets a notification and sees it on the dashboard. Colleagues of the same branch can read the wall.
- **Who:** Everyone reads. Team Leads, Branch Managers, HR and Super Admin give.

### Feature 29: Announcements
- **What it does:** Company notice board. News can be for everyone, one branch or one role, and can hide itself on a date.
- **How to use:** Everyone reads. Branch Managers, HR and Super Admin publish with **New announcement** (title, message, audience, and an optional **Hide after** date up to one year ahead). Only HR and Super Admin can choose **Everyone**. A Branch Manager chooses **A branch** (their own) or **A role** in that branch. To take news down, switch on **Manage** and press **Withdraw**. There is no edit button: withdraw and publish again.
- **Who:** All roles read.

### Feature 30: Notifications
- **What it does:** One place for every alert, reminder and update sent to you. The bell on the top bar shows unread count.
- **How to use:** Filter with All, Unread, Alerts, Reminders. Click an item to open its page. Use **Mark all as read** to clear the bell.
- **Who:** All roles.

### Feature 31: My profile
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

### Feature 32: Settings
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

### Feature 33: Activity history
- **What it does:** Read-only list of who did what and when: sign-ins, user changes, edits, screen and webcam views, camera views.
- **How to use:** Open **Activity history**, type an action name such as login_failed in the filter, and move between pages of 25.
- **Who:** Super Admin only.

### Feature 34: DEMPO assistant
- **What it does:** A guide to the whole app. Ask in English, Urdu or Roman Urdu and it gives the steps for your role. With a Google Gemini key on the server it writes smarter answers in your language; without it, it answers from the built-in manual in English. It can speak and listen, and asks you to confirm before it does anything.
- **How to use:** Press the headset icon. Type or press the microphone. Try "How do I request leave?" or "What can I do here?". Hands-free mode lets you talk and say "stop" to interrupt. The chat stays when you change page.
- **Note:** In our test with the Gemini model it pointed to the right page for all 82 test questions. That test did not check every sentence of every answer.
- **Who:** All roles.

### Feature 35: Top bar tools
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

**Team Lead** (a Super Admin first gives a person the Team Lead role and puts them in a team)
1. Check that only the team's people are shown under Attendance, Tasks and Scores.
2. Create a meeting for the team and recognise one person.

**New features (any role)**
1. Open Calendar and click a day with a dot.
2. As Manager, recognise an employee; then sign in as Employee and look at the dashboard.
3. As Manager, create a meeting; as Employee, accept it.
4. As Manager, open Reports and press "E-mail me the weekly summary".

---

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

- **Camera AI.** On public test videos, posture was right in 5 of 5 close clips. "Working or idle" was right in only 3 of 6 clips in one test and 6 of 9 in another (our target is 80 %), so do not judge people on it. It feeds the Active time part of the score (35 % by default), so lower that weight in Settings > Scoring until it is proven. In a crowded office picture it found 36 of 51 people; people far from the camera are often missed. These were public videos, not your office.
- **E-mail** (activation links, weekly summary) and **phone push notices** need the company mail and push settings before anything is sent.
- **Assistant:** the free AI key can be busy or limited; the built-in guide answers then. Use a paid key before real staff data is used.
- Screens are in English. The assistant also understands Urdu and Roman Urdu.
- My Wallet is an estimate, not a payslip.
- On the test site the five-minute checks (time-based alerts) run when someone has the app open. On an office server they run by themselves.
