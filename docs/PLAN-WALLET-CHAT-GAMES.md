# Plan: My Wallet, Team Chat, Games, Tasks and Profile polish (17 Dec 2026)

Review: before this work there was no salary field, no chat and no game. Tasks had a board only (no month summary). Profile could change name, phone, photo and password; the sign-in name is the email and is changed by the administrator.

## 1. My Wallet (page "Wallet", every employee)
- New field `monthly_salary` on the employee (HR / Super Admin set it in the employee form). Only the person, HR and the Super Admin can see it. Managers cannot.
- Page shows for a chosen month: monthly salary, working days, days present, late days, leave days (approved leave is paid), absent days, estimated deduction (salary / working days x absent days), **estimated take-home**, plus my tasks of the month (To do, In progress, Review, Done).
- It is an *estimate*, not a payslip: no tax, bonus or advance. Said on the page.

## 2. Team chat (page "Chat")
- Channels: **Everyone**, **My branch**, and **direct messages** to one colleague. Text only, max 1000 characters. Refreshes every few seconds (no websockets needed on Vercel).
- Your own messages can be deleted by you; HR and Super Admin can delete any message (audited). Chat is stored on the company's server and the monitoring notice says so.
- A nickname (optional, set in My profile) is shown next to the name.

## 3. Games (page "Games")
- Snake, 2048 and Memory match, played in the browser (keyboard or swipe/tap buttons on a phone).
- Best score per game is saved; a company leaderboard (top 10) per game.

## 4. Tasks and Profile
- Tasks: a month summary strip (To do / In progress / Review / Done / Overdue) with a month picker.
- Profile: add a nickname; keep name, phone, photo, password; show employee code, branch, salary shortcut to Wallet.

## Build order
Backend (migration 0019, wallet, chat, game scores, tests) -> app screens -> navigation -> checks -> browser check -> docs -> Neon migration -> push -> CI.
