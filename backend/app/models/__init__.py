"""Import every model here so Alembic and create_all can see them."""

from app.models.attendance import Attendance, Holiday, LeavePolicy, LeaveRequest, Shift
from app.models.audit import AuditLog
from app.models.auth_token import PasswordToken
from app.models.camera import Camera, Zone
from app.models.document import Document
from app.models.employee import Employee
from app.models.notification import Announcement, Notification
from app.models.organization import Branch, Department
from app.models.posture import PostureEvent
from app.models.task import Task, TaskAttachment, TaskComment
from app.models.user import RefreshToken, Role, User

__all__ = [
    "Announcement", "Attendance", "AuditLog", "Branch", "Camera", "Department", "Document", "Employee", "Holiday",
    "LeavePolicy", "LeaveRequest", "Notification", "PasswordToken", "PostureEvent", "RefreshToken", "Role", "Shift",
    "Task", "TaskAttachment", "TaskComment", "User", "Zone",
]
