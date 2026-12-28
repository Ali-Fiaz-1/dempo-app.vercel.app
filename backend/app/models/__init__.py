"""Import every model here so Alembic and create_all can see them."""

from app.models.alert import Alert
from app.models.attendance import (
    Attendance,
    CorrectionRequest,
    Holiday,
    LeavePolicy,
    LeaveRequest,
    RosterEntry,
    Shift,
    SwapRequest,
)
from app.models.audit import AuditLog
from app.models.auth_token import PasswordToken
from app.models.camera import Camera, CameraSnapshot, CameraStatusChange, CameraViewLog, Zone, ZoneCount
from app.models.document import Document
from app.models.employee import Employee
from app.models.face import FaceChallenge, FaceProfile
from app.models.meeting import Meeting, MeetingInvitee
from app.models.notification import Announcement, Notification
from app.models.organization import Branch, Department
from app.models.photo import Photo
from app.models.posture import PostureEvent
from app.models.push import PushSubscription
from app.models.score import DailyScore, ScoreRule
from app.models.settings import CompanySettings
from app.models.social import ChatAttachment, ChatMessage, GameScore, Recognition
from app.models.suggestion import Suggestion, Webhook
from app.models.task import Task, TaskAttachment, TaskComment
from app.models.team import Team, TeamMember
from app.models.threshold_profile import ThresholdProfile
from app.models.user import RefreshToken, Role, User
from app.models.view_session import ViewSession

__all__ = [
    "Recognition",
    "Alert", "Announcement", "Attendance", "AuditLog", "Branch", "Camera", "CameraSnapshot",
    "CameraStatusChange", "CameraViewLog", "ChatAttachment", "ChatMessage", "CompanySettings",
    "CorrectionRequest", "DailyScore", "Department", "Document", "Employee", "FaceChallenge", "FaceProfile", "GameScore", "Holiday", "LeavePolicy",
    "LeaveRequest", "Meeting", "MeetingInvitee", "Notification", "PasswordToken", "Photo", "PostureEvent", "PushSubscription", "RefreshToken", "Role",
    "RosterEntry",
    "ScoreRule", "Shift", "Suggestion", "SwapRequest", "Task", "TaskAttachment", "TaskComment", "Team", "TeamMember", "ThresholdProfile", "User", "ViewSession",
    "Webhook", "Zone", "ZoneCount",
]
