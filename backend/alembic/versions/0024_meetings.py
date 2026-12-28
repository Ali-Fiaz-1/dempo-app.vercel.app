"""meetings with invitations, and the meetings permissions

Revision ID: 0024
Revises: 0023
Create Date: 2026-12-28 17:00:00
"""
import json
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0024'
down_revision: str | None = '0023'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

GRANT = {
    "super_admin": ["meetings.create", "meetings.view"],
    "hr_manager": ["meetings.create", "meetings.view"],
    "branch_manager": ["meetings.create", "meetings.view"],
    "team_lead": ["meetings.create", "meetings.view"],
    "employee": ["meetings.view"],
}


def upgrade() -> None:
    op.create_table(
        'meetings',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('title', sa.String(200), nullable=False),
        sa.Column('agenda', sa.Text()),
        sa.Column('kind', sa.String(12), nullable=False),
        sa.Column('starts_at', sa.DateTime(), nullable=False),
        sa.Column('duration_minutes', sa.Integer(), nullable=False),
        sa.Column('link', sa.String(500)),
        sa.Column('status', sa.String(10), nullable=False, server_default='active'),
        sa.Column('organizer_id', sa.Uuid(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('branch_id', sa.Uuid(), sa.ForeignKey('branches.id', ondelete='SET NULL')),
        sa.Column('team_id', sa.Uuid(), sa.ForeignKey('teams.id', ondelete='SET NULL')),
        sa.Column('department_id', sa.Uuid(), sa.ForeignKey('departments.id', ondelete='SET NULL')),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_meetings_starts_at', 'meetings', ['starts_at'])
    op.create_index('ix_meetings_organizer_id', 'meetings', ['organizer_id'])
    op.create_table(
        'meeting_invitees',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('meeting_id', sa.Uuid(), sa.ForeignKey('meetings.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('response', sa.String(10), nullable=False, server_default='pending'),
        sa.UniqueConstraint('meeting_id', 'user_id', name='uq_meeting_invitee'),
    )
    op.create_index('ix_meeting_invitees_meeting_id', 'meeting_invitees', ['meeting_id'])
    op.create_index('ix_meeting_invitees_user_id', 'meeting_invitees', ['user_id'])

    bind = op.get_bind()
    roles = sa.table('roles', sa.column('id', sa.Uuid()), sa.column('key', sa.String()), sa.column('permissions', sa.JSON()))
    for row in bind.execute(sa.select(roles.c.id, roles.c.key, roles.c.permissions)).all():
        extra = GRANT.get(row.key)
        if extra:
            current = row.permissions if isinstance(row.permissions, list) else json.loads(row.permissions or "[]")
            bind.execute(roles.update().where(roles.c.id == row.id).values(permissions=current + [p for p in extra if p not in current]))


def downgrade() -> None:
    op.drop_table('meeting_invitees')
    op.drop_table('meetings')
