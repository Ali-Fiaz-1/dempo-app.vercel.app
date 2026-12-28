# ruff: noqa: E501
"""Every page of the app: its address, what it is for and who has it. The assistant can open these pages for the user."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Screen:
    route: str
    label: str
    what: str
    who: str  # plain words: who sees this page
    words: tuple[str, ...] = ()


SCREENS: tuple[Screen, ...] = (
    Screen("/dashboard", "Dashboard", "Today at a glance: attendance, tasks, score, announcements; managers also see team numbers.", "everyone", ("home", "overview", "start")),
    Screen("/live", "Live board", "Who is working, idle, absent or on leave right now; ask an employee to share their screen or webcam.", "Branch Manager, Super Admin", ("monitoring", "presence", "who is in", "view screen")),
    Screen("/wall", "Office TV", "Full-screen live board for an office TV.", "Branch Manager, Super Admin", ("tv", "office TV")),
    Screen("/employees", "Employees", "Employee list, add and edit, documents, CNIC, salary, import from CSV or Excel.", "Branch Manager (own branch), HR, Super Admin", ("staff", "people", "import", "cnic", "salary")),
    Screen("/teams", "Teams", "Teams with a lead and members; a Team Lead sees only the people of the teams they lead.", "Branch Manager, HR, Super Admin create; Team Lead reads their own", ("team lead", "group", "members")),
    Screen("/branches", "Branches", "Branches, their working hours, office network and check-in method.", "HR, Super Admin", ("office", "location")),
    Screen("/faces", "Register faces", "Who has registered their face; HR can reset a face.", "HR, Super Admin", ("face", "biometric")),
    Screen("/users", "Accounts & access", "Create accounts (temporary password + 24-hour activation link), resend the link, roles and permissions.", "HR, Super Admin", ("accounts", "invite", "permissions")),
    Screen("/attendance", "Attendance", "Check in and out, month calendar, corrections, roster and shift swaps.", "everyone", ("check in", "check out", "late", "timesheet", "correction", "roster", "swap")),
    Screen("/kiosk", "Check-in desk", "Face check-in screen for a tablet at the door.", "Branch Manager, HR, Super Admin", ("tablet", "door")),
    Screen("/leave", "Leave", "Request leave, see the balance, approve or reject requests.", "everyone (approving: managers, HR)", ("vacation", "holiday request", "sick", "annual", "casual")),
    Screen("/shifts", "Shifts & holidays", "Shifts per branch and the holiday list.", "HR, Super Admin", ("shift", "holiday")),
    Screen("/tasks", "Tasks", "Task board: To do, In progress, Review, Done, with month strip.", "everyone", ("todo", "kanban", "work")),
    Screen("/wallet", "My Wallet", "Monthly salary estimate, working days, absences and tasks of the month.", "everyone", ("salary", "pay", "money", "violet")),
    Screen("/meetings", "Meetings", "Meetings with a pasted Google Meet or Zoom link; invite a department, team, group or one person; accept or decline.", "everyone reads and answers; Team Lead, Branch Manager, HR, Super Admin create", ("meeting", "invite", "zoom", "google meet", "call")),
    Screen("/calendar", "Calendar", "Month view of your shifts, meetings, leave, holidays and task due dates.", "everyone", ("calendar", "month", "schedule")),
    Screen("/recognition", "Recognition", "Managers praise good work; the person sees it on their dashboard.", "everyone reads; Team Lead, Branch Manager, HR, Super Admin give", ("praise", "award", "thank", "appreciate", "badge")),
    Screen("/chat", "Team chat", "Chat with everyone, your branch or one colleague.", "everyone", ("message", "dm", "talk")),
    Screen("/games", "Games", "Snake, 2048 and Memory match with a top-10 list.", "everyone", ("play", "snake", "2048", "memory")),
    Screen("/announcements", "Announcements", "Company or branch messages.", "Branch Manager, HR, Super Admin write; everyone reads", ("news", "notice")),
    Screen("/webcam", "My webcam", "Use this computer's camera for posture and activity (no video leaves the computer).", "employees", ("camera", "posture")),
    Screen("/cameras", "Cameras", "Register IP cameras, draw seat areas, camera health.", "Super Admin", ("rtsp", "zones", "security camera")),
    Screen("/alerts", "Alerts", "Inactivity, posture, score drop, camera offline and other alerts; acknowledge them; push notifications.", "everyone (own); managers (team)", ("warning", "push")),
    Screen("/suggestions", "Suggestions", "Written advice with evidence for managers.", "Branch Manager, HR, Super Admin", ("advice", "forecast")),
    Screen("/scores", "Scores", "Daily efficiency score, rankings, trends.", "everyone (own); managers (team)", ("performance", "efficiency", "rank")),
    Screen("/reports", "Reports", "PDF, Excel or CSV reports: attendance, tasks, posture, performance, branch comparison, timesheet.", "everyone (own); managers, HR", ("export", "download", "pdf", "excel")),
    Screen("/settings", "Settings", "Company settings, scoring weights, security, retention, system status.", "Super Admin", ("configuration", "setup", "smtp")),
    Screen("/audit", "Activity history", "Who did what and when.", "Super Admin", ("history", "log")),
    Screen("/notifications", "Notifications", "Everything sent to you; mark as read.", "everyone", ("bell", "inbox")),
    Screen("/profile", "My profile", "Name, phone, photo, password, nickname, face registration, two-step sign-in, download my data.", "everyone", ("account", "password", "photo", "two-step", "mfa", "face")),
)

ROUTES = {s.route for s in SCREENS}
BY_ROUTE = {s.route: s for s in SCREENS}


def screens_text() -> str:
    return "\n".join(f"- {s.route} ({s.label}): {s.what} Who: {s.who}." for s in SCREENS)
