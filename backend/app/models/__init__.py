"""Import every model here so Alembic and create_all can see them."""

from app.models.attendance import Holiday, Shift
from app.models.audit import AuditLog
from app.models.auth_token import PasswordToken
from app.models.camera import Camera, Zone
from app.models.employee import Employee
from app.models.organization import Branch, Department
from app.models.user import RefreshToken, Role, User

__all__ = [
    "AuditLog", "Branch", "Camera", "Department", "Employee", "Holiday", "PasswordToken",
    "RefreshToken", "Role", "Shift", "User", "Zone",
]
