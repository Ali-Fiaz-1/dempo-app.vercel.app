"""Permission keys and the default role matrix (Requirements & Delivery Plan, Section 6).

Each role has a *scope* that limits which records it can see:
  all    -> every branch
  branch -> only the user's own branch
  team   -> the employees of the teams the user leads (and the user's own records)
  self   -> only the user's own records
The Super Admin can change role permissions later (AUTH-10).
"""

from enum import StrEnum


class Scope(StrEnum):
    ALL = "all"
    BRANCH = "branch"
    TEAM = "team"
    SELF = "self"


class P(StrEnum):
    SETTINGS_MANAGE = "settings.manage"
    AUDIT_VIEW = "audit.view"
    USERS_MANAGE = "users.manage"
    USERS_CREATE_EMPLOYEE = "users.create_employee"
    USERS_VIEW = "users.view"
    USERS_DEACTIVATE = "users.deactivate"
    BRANCHES_MANAGE = "branches.manage"
    BRANCHES_VIEW = "branches.view"
    CAMERAS_MANAGE = "cameras.manage"
    CAMERAS_VIEW = "cameras.view"
    EMPLOYEES_MANAGE = "employees.manage"
    EMPLOYEES_VIEW = "employees.view"
    ATTENDANCE_MANAGE = "attendance.manage"
    ATTENDANCE_APPROVE = "attendance.approve"
    ATTENDANCE_SELF = "attendance.self"
    ATTENDANCE_SETTINGS = "attendance.settings"  # shifts and holidays
    TASKS_MANAGE = "tasks.manage"
    TASKS_VIEW = "tasks.view"
    TASKS_SELF = "tasks.self"
    MONITORING_VIEW = "monitoring.view"
    MONITORING_SELF = "monitoring.self"
    SCORES_VIEW = "scores.view"
    SCORES_SELF = "scores.self"
    REPORTS_VIEW = "reports.view"
    REPORTS_SELF = "reports.self"
    AI_VIEW = "ai.view"
    AI_SELF = "ai.self"
    ALERTS_VIEW = "alerts.view"
    ALERTS_SELF = "alerts.self"
    ANNOUNCEMENTS_MANAGE = "announcements.manage"
    ANNOUNCEMENTS_VIEW = "announcements.view"
    TEAMS_MANAGE = "teams.manage"  # create teams, choose the lead and the members
    TEAMS_VIEW = "teams.view"
    MEETINGS_CREATE = "meetings.create"  # create meetings and invite people
    MEETINGS_VIEW = "meetings.view"  # see and answer the meetings I am invited to
    RECOGNITION_GIVE = "recognition.give"  # praise the good work of the people I look after


ALL_PERMISSIONS: list[str] = [p.value for p in P]


class RoleKey(StrEnum):
    SUPER_ADMIN = "super_admin"
    BRANCH_MANAGER = "branch_manager"
    HR_MANAGER = "hr_manager"
    TEAM_LEAD = "team_lead"
    EMPLOYEE = "employee"


DEFAULT_ROLES: dict[str, dict] = {
    RoleKey.SUPER_ADMIN: {
        "name": "Super Admin",
        "description": "Full control of the platform.",
        "scope": Scope.ALL,
        "permissions": ALL_PERMISSIONS,
    },
    RoleKey.BRANCH_MANAGER: {
        "name": "Branch Manager",
        "description": "Monitors and manages the team of their own branch.",
        "scope": Scope.BRANCH,
        "permissions": [
            P.BRANCHES_VIEW, P.CAMERAS_VIEW, P.EMPLOYEES_VIEW,
            P.ATTENDANCE_MANAGE, P.ATTENDANCE_APPROVE, P.ATTENDANCE_SELF,
            P.TASKS_MANAGE, P.TASKS_VIEW, P.MONITORING_VIEW, P.SCORES_VIEW,
            P.REPORTS_VIEW, P.AI_VIEW, P.ALERTS_VIEW,
            P.ANNOUNCEMENTS_MANAGE, P.ANNOUNCEMENTS_VIEW, P.TEAMS_MANAGE, P.TEAMS_VIEW, P.MEETINGS_CREATE, P.MEETINGS_VIEW, P.RECOGNITION_GIVE,
        ],
    },
    RoleKey.HR_MANAGER: {
        "name": "HR Manager",
        "description": "Manages employee records, attendance and leave across branches.",
        "scope": Scope.ALL,
        "permissions": [
            P.USERS_CREATE_EMPLOYEE, P.USERS_VIEW, P.USERS_DEACTIVATE, P.BRANCHES_VIEW,
            P.EMPLOYEES_MANAGE, P.EMPLOYEES_VIEW, P.ATTENDANCE_SETTINGS,
            P.ATTENDANCE_MANAGE, P.ATTENDANCE_APPROVE, P.ATTENDANCE_SELF, P.TASKS_VIEW, P.SCORES_VIEW,
            P.REPORTS_VIEW, P.AI_VIEW, P.ALERTS_VIEW,
            P.ANNOUNCEMENTS_MANAGE, P.ANNOUNCEMENTS_VIEW, P.TEAMS_MANAGE, P.TEAMS_VIEW, P.MEETINGS_CREATE, P.MEETINGS_VIEW, P.RECOGNITION_GIVE,
        ],
    },
    RoleKey.TEAM_LEAD: {
        "name": "Team Lead",
        "description": "Leads one or more teams: sees and guides only the people in those teams.",
        "scope": Scope.TEAM,
        "permissions": [
            P.EMPLOYEES_VIEW, P.ATTENDANCE_MANAGE, P.ATTENDANCE_APPROVE, P.ATTENDANCE_SELF,
            P.TASKS_MANAGE, P.TASKS_VIEW, P.MONITORING_VIEW, P.SCORES_VIEW, P.REPORTS_VIEW,
            P.ALERTS_VIEW, P.ANNOUNCEMENTS_VIEW, P.TEAMS_VIEW, P.MEETINGS_CREATE, P.MEETINGS_VIEW, P.RECOGNITION_GIVE,
        ],
    },
    RoleKey.EMPLOYEE: {
        "name": "Employee",
        "description": "Sees their own profile, attendance, tasks, score and alerts.",
        "scope": Scope.SELF,
        "permissions": [
            P.ATTENDANCE_SELF, P.TASKS_SELF, P.MONITORING_SELF, P.SCORES_SELF,
            P.REPORTS_SELF, P.AI_SELF, P.ALERTS_SELF, P.ANNOUNCEMENTS_VIEW, P.MEETINGS_VIEW,
        ],
    },
}
