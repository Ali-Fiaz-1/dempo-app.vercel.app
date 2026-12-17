# DEMPO audit: what the project has, what works, what to add (17 Dec 2026)

Done from the code (32 API route files, 180 API operations, 23 app feature folders, an AI service) and from running the checks today.
"Verified" means a check ran today and passed. "Not verified" means no check could prove it from here (real camera, real phone, real server).

## 1. What the project contains

| Area | What it does | Verified today |
|---|---|---|
| Sign-in and accounts | Email and password, 15-minute session with refresh, lock after 5 wrong passwords, password reset by emailed link, set-password link for new users, 4 roles, role permissions editable by the Super Admin, deactivate/reactivate, monitoring notice accepted on first sign-in | Yes (66 API checks, security sweep) |
| Profile | Name, phone, password, **photo upload** (new), face enrolment | Yes |
| Organisation | Branches (manager, working days, office network, check-in mode: button / face or button / face only), departments, shifts with grace minutes, holidays per branch | Yes |
| Employees | List with search and filters, add/edit, profile tabs, **CNIC stored encrypted**, documents (PDF/JPG/PNG up to 10 MB), CSV/Excel import with row checks, photo | Yes |
| Attendance | Manual check-in/out (labelled "manual"), **face check-in** (liveness action, 1:1 match), kiosk with face recognition for a door tablet, late and early minutes, breaks from camera absence, daily table, corrections with reason, month calendar, absent-day detection | Yes by API. Face check-in worked on your real camera today (12:01). |
| Leave | Annual/Sick/Casual, balance, approval by manager, cancel, calendar | Yes |
| Tasks | Board (To do, In progress, Review, Done), priority, due date, comments, attachments, review/approve, overdue highlight, completion rate | Yes |
| Scores | Daily 0-100 score from attendance, activity, posture, tasks; editable weights; breakdown with reasons; rankings, trends, forecast | Yes |
| Live monitoring | Live board with states, posture, time in state; screen view and webcam view with employee consent and a log of every view; wall display for an office TV | Partly. Live view was tested between two laptops. Wall display tested locally. |
| AI service | Person detection, 17-point pose, posture and movement per minute, zones (seat, restricted, entry/exit), simulated cameras from video, threshold profiles | Tests pass. **Accuracy is below target** (posture 75%, movement 50% against 85%). |
| Cameras | Register cameras, draw zones, health (online/degraded/offline), frame interval, live view of IP cameras, browser webcam mode | Camera registration and health by API only. Real IP camera: not verified. |
| Alerts | Inactivity, bad posture, score drop, camera offline, restricted zone, late, overwork; one alert per repeat; acknowledge; Web Push | Alerts yes. **Push on a real phone: not verified, and not turned on in staging.** |
| Notifications and announcements | Centre with unread count, reminders, announcements per audience | Yes |
| AI suggestions | Nightly rules (at least 10), written advice with evidence, accept/dismiss/done | Yes |
| Reports | Employee, Attendance, Tasks, Posture, Posture log, Performance, Branch comparison; PDF, Excel, CSV | Yes (formats). The 500-employee export time is not measured. |
| Admin | Settings, webhooks, audit log with filters, data retention job (default 12 months), threshold profiles | Yes |
| Operations | Scheduler, backup and restore, security headers, server package (Docker + HTTPS), first-admin command, 3 manuals | Yes in CI (full stack, backup, wipe, restore, sign in). **A real server install is not done.** |
| App | PWA: installable, cached shell, phone layout, dark/light theme, command palette | Layout checked at 360 px. Install and offline on a real phone: not verified. |

Today's checks: backend, app and AI test suites green, 66 of 66 API acceptance checks, security sweep clean, CI green on `76f9d72`.
One acceptance check was flaky (it picked a random single day that could be a weekly off). I fixed it by requesting a whole week.

## 2. What does not work yet or is not proven

1. **AI accuracy is below the 85% target** (posture 75%, movement 50%). Biggest risk for the final test.
2. **Email (SMTP) is not set up.** Reset links, new-user links and email alerts do not arrive until it is.
3. **Push notifications are off on staging** (VAPID keys are not set on Vercel). Untested on a real phone.
4. **No real server install yet.** The package passes CI. It has not run on a real VPS, so the load test is only a laptop result.
5. **Real cameras:** no real IP camera or CCTV stream has been tested. Only simulated videos and the browser webcam.
6. **Face check-in in dim light:** fixed today (brightening, "Too dark" message), normal light proven on your camera. Dim room still to try.
7. **Requirement proof:** 79 of 124 requirement IDs have no test that names them. They need a hand walk-through on 18 Dec.
8. One flaky app test (`live_monitoring_test`) failed once under load and passed on rerun.

## 3. Mandatory before the final test (my recommendation)

| # | Item | Why | Who |
|---|---|---|---|
| M1 | Set up SMTP and test a reset email and a new-user email | Users cannot get accounts or reset passwords without it | You give the mail details, I set up |
| M2 | Install on a real server, run the load test and the backup/restore there | Proves NFR-01, 06, 07 on the real thing | You give a server, I do the install |
| M3 | Turn on push (VAPID on Vercel) and test on a real Android phone | ALRT-08 | Needs your approval for the Vercel change |
| M4 | Improve AI accuracy (posture, movement) with real clips from the client's office | Below target today | I work on it; needs real clips |
| M5 | Walk the 79 unnamed requirement IDs by hand with the owner on 18 Dec | Proof for the client | Together |
| M6 | A **written monitoring policy and consent text** reviewed by someone who knows the law | See section 5 | Owner/legal |
| M7 | Change all demo passwords and hide demo accounts on the real server (`SHOW_DEMO_ACCOUNTS=false`) | Demo accounts are public in staging | I do it at install |

## 4. Suggested additions (not in the approved scope; each needs your decision)

Ranked by value for this product. Effort is my estimate for me to build and test.

> **Update 17 Dec 2026:** the six *High value* items (1 to 6) were approved and built (migrations 0016 to 0018, tests in `test_mfa`, `test_corrections`, `test_roster`, `test_privacy`, `test_reports`, `test_ops`). Not yet tried by a person on a real phone or in a real office: the authenticator app on a phone (no QR code, the key is typed), swap requests with two real people, and the erase on real data. Two-step sign-in is offered to everyone but is not forced for Super Admin and HR.
>
> **Update 18 Dec 2026:** also built at the owner's request (see `PLAN-WALLET-CHAT-GAMES.md`, migration 0019): My Wallet (salary estimate), team chat, games (Snake, 2048, Memory match with leaderboard), task month strip, nickname. Not tried yet: chat with two real people at once, and the games on a phone. There is no payroll: the wallet is an estimate and uses one rule (one day's pay per absent day).

**High value**
1. **Two-step sign-in (authenticator app) for Super Admin and HR.** They hold CNIC, documents and the camera views. Today it is a password only. 1-2 days.
2. **Overtime and timesheet export per month** (hours, late, early, breaks, overtime) as one sheet for payroll. Payroll itself is not needed; the export is. 1 day.
3. **Shift roster** (who works which shift on which day, weekly view, shift swap request). Today a person has one fixed shift. 3-4 days.
4. **Attendance regularisation request**: the employee asks to correct a day, the manager approves. Now only a manager can edit. 1 day.
5. **Data download and delete for one employee** (their records, on request). Good practice and protects the owner. 1-2 days.
6. **Error and uptime monitoring** (an error tracker plus an uptime check) for the real server. Today nobody is told if it breaks. 1 day.

**Medium value**
7. **Performance reviews / goals** (review cycle, manager rating, self review). Most HR products have it. 4-5 days.
8. **Employee onboarding checklist** (documents, face enrolment, notice accepted, assigned shift). 2 days.
9. **Recognition** (a manager gives a short thanks that shows on the dashboard). 1 day.
10. **Calendar file (.ics) for leave and holidays.** 0.5 day.
11. **Urdu language** option. English only today (stated in the requirements). 3-5 days.
12. **Rate limit on all routes**, not only sign-in (stops a script hammering the API). 0.5 day.
13. **Mobile check-in with location** (GPS fence around the office) for field staff. Needs a clear privacy rule first. 2-3 days.

**Low value / later**
14. A native Android/iOS app (the PWA covers most of it).
15. Payroll and tax calculation (a separate product; skip unless the client asks).
16. Integrations (Slack, Google Calendar, accounting).

## 5. Risks to tell the client

- **Legal.** I found no Pakistani law that covers workplace camera monitoring specifically. The Personal Data Protection Bill was still a draft in mid-2026, and the employee-privacy rules are unclear. PECA 2016 section 16 restricts collecting personal data without consent. I could not confirm how it applies to office cameras. The system already shows a notice, asks for consent, keeps no video, and logs screen views. Ask a lawyer to review the notice text (M6).
- **Trust.** Industry write-ups say the best tools avoid tracking every click, because it hurts trust. DEMPO is already on the safe side (numbers only, consent first). Keep it that way and do not add keystroke or screenshot capture.
- **AI fairness.** Scores come from a model that is below its accuracy target. Show the breakdown and the "uncertain minutes do not count" rule to managers, and do not use the score alone for discipline.

## 6. Sources

- [Best employee monitoring software 2026, G2](https://learn.g2.com/best-employee-monitoring-software?hs_amp=true)
- [10 best employee monitoring software in 2026, ClickUp](https://clickup.com/blog/employee-monitoring-software/)
- [Best employee monitoring software, Jibble](https://www.jibble.io/best-employee-monitoring-software)
- [Top features to look for in HR software, Workday](https://blog.workday.com/en-gb/top-features-look-hr-software-small-businesses.html)
- [15 must-have HR system features for 2026, TechnologyAdvice](https://technologyadvice.com/human-resources/hr-system-features/)
- [Must-have HR software features, TechTarget](https://www.techtarget.com/enterprise-software/tip/20-must-have-HR-software-features-and-system-requirements)
- [Data protection and privacy 2026, Pakistan, Chambers](https://chambers.com/practice-guides/guides/data-protection-privacy-2026/pakistan/law-and-practice)
- [Data protection in Pakistan, DLA Piper](https://www.dlapiperdataprotection.com/?c=PK)

Most of the market sources are vendor pages, so treat their rankings as marketing. I used them only to see which features are common.
