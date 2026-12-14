"""ANNC-01: who sees an announcement, and who may manage it."""

from sqlalchemy import Select, and_, or_, select

from app.api.deps import has_permission, user_scope
from app.core.permissions import P, Scope
from app.models import Announcement, User
from app.services import attendance_service as att


def state(item: Announcement) -> str:
    """active | withdrawn | expired"""
    if item.status == "withdrawn":
        return "withdrawn"
    if item.expires_at is not None and item.expires_at <= att.utcnow():
        return "expired"
    return "active"


def visible_to(user: User) -> Select:
    """Active, not expired announcements whose audience includes the user."""
    audience = or_(
        Announcement.audience == "all",
        and_(Announcement.audience == "branch", Announcement.branch_id == user.branch_id),
        and_(
            Announcement.audience == "role", Announcement.role_id == user.role_id,
            or_(Announcement.branch_id.is_(None), Announcement.branch_id == user.branch_id),
        ),
    )
    return select(Announcement).where(
        Announcement.status == "active",
        or_(Announcement.expires_at.is_(None), Announcement.expires_at > att.utcnow()),
        audience,
    )


def can_manage(user: User, item: Announcement) -> bool:
    """Super Admin and HR (scope all): every announcement. A Branch Manager: those for their own branch only."""
    if not has_permission(user, P.ANNOUNCEMENTS_MANAGE):
        return False
    if user_scope(user) == Scope.ALL:
        return True
    return item.branch_id is not None and item.branch_id == user.branch_id


def manageable(user: User) -> Select:
    query = select(Announcement)
    if user_scope(user) != Scope.ALL:
        query = query.where(Announcement.branch_id == user.branch_id)
    return query
