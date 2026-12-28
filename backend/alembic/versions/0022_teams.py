"""teams, the Team Lead role and the teams permissions

Revision ID: 0022
Revises: 0021
Create Date: 2026-12-28 12:00:00
"""
import json
import uuid
from collections.abc import Sequence
from datetime import datetime

import sqlalchemy as sa
from alembic import op

revision: str = '0022'
down_revision: str | None = '0021'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TEAM_LEAD_PERMISSIONS = [
    "employees.view", "attendance.manage", "attendance.approve", "attendance.self", "tasks.manage", "tasks.view",
    "monitoring.view", "scores.view", "reports.view", "alerts.view", "announcements.view", "teams.view",
]


def upgrade() -> None:
    op.create_table(
        'teams',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('description', sa.Text()),
        sa.Column('branch_id', sa.Uuid(), sa.ForeignKey('branches.id', ondelete='CASCADE'), nullable=False),
        sa.Column('lead_user_id', sa.Uuid(), sa.ForeignKey('users.id', ondelete='SET NULL')),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.UniqueConstraint('branch_id', 'name', name='uq_team_branch_name'),
    )
    op.create_index('ix_teams_branch_id', 'teams', ['branch_id'])
    op.create_index('ix_teams_lead_user_id', 'teams', ['lead_user_id'])
    op.create_table(
        'team_members',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('team_id', sa.Uuid(), sa.ForeignKey('teams.id', ondelete='CASCADE'), nullable=False),
        sa.Column('employee_id', sa.Uuid(), sa.ForeignKey('employees.id', ondelete='CASCADE'), nullable=False),
        sa.UniqueConstraint('team_id', 'employee_id', name='uq_team_member'),
    )
    op.create_index('ix_team_members_team_id', 'team_members', ['team_id'])
    op.create_index('ix_team_members_employee_id', 'team_members', ['employee_id'])

    # the new permissions for the roles that manage teams, and the Team Lead role itself
    bind = op.get_bind()
    roles = sa.table(
        'roles', sa.column('id', sa.Uuid()), sa.column('key', sa.String()), sa.column('name', sa.String()), sa.column('description', sa.Text()),
        sa.column('scope', sa.String()), sa.column('permissions', sa.JSON()), sa.column('is_system', sa.Boolean()),
        sa.column('created_at', sa.DateTime()), sa.column('updated_at', sa.DateTime()),
    )
    wanted = {"super_admin": ["teams.manage", "teams.view"], "hr_manager": ["teams.manage", "teams.view"], "branch_manager": ["teams.manage", "teams.view"]}
    for row in bind.execute(sa.select(roles.c.id, roles.c.key, roles.c.permissions)).all():
        extra = wanted.get(row.key)
        if extra:
            current = row.permissions if isinstance(row.permissions, list) else json.loads(row.permissions or "[]")
            merged = current + [p for p in extra if p not in current]
            bind.execute(roles.update().where(roles.c.id == row.id).values(permissions=merged))
    if bind.execute(sa.select(roles.c.id).where(roles.c.key == 'team_lead')).first() is None:
        now = datetime.utcnow()
        bind.execute(roles.insert().values(
            id=uuid.uuid4(), key='team_lead', name='Team Lead', is_system=True, scope='team', permissions=TEAM_LEAD_PERMISSIONS,
            description='Leads one or more teams: sees and guides only the people in those teams.', created_at=now, updated_at=now,
        ))


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(sa.text("DELETE FROM roles WHERE key = 'team_lead' AND id NOT IN (SELECT role_id FROM users WHERE role_id IS NOT NULL)"))
    op.drop_table('team_members')
    op.drop_table('teams')
