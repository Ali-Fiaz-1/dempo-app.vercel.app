"""recognitions, the recognition permission and the weekly report switch

Revision ID: 0026
Revises: 0025
Create Date: 2026-12-28 23:00:00
"""
import json
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0026'
down_revision: str | None = '0025'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ROLES = ("super_admin", "hr_manager", "branch_manager", "team_lead")


def upgrade() -> None:
    op.create_table(
        'recognitions',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('employee_id', sa.Uuid(), sa.ForeignKey('employees.id', ondelete='CASCADE'), nullable=False),
        sa.Column('from_user_id', sa.Uuid(), sa.ForeignKey('users.id', ondelete='SET NULL')),
        sa.Column('badge', sa.String(20), nullable=False),
        sa.Column('message', sa.String(300), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_recognitions_employee_id', 'recognitions', ['employee_id'])
    op.create_index('ix_recognitions_created_at', 'recognitions', ['created_at'])
    op.add_column('company_settings', sa.Column('weekly_report_enabled', sa.Boolean(), nullable=False, server_default=sa.false()))

    bind = op.get_bind()
    roles = sa.table('roles', sa.column('id', sa.Uuid()), sa.column('key', sa.String()), sa.column('permissions', sa.JSON()))
    for row in bind.execute(sa.select(roles.c.id, roles.c.key, roles.c.permissions)).all():
        if row.key in ROLES:
            current = row.permissions if isinstance(row.permissions, list) else json.loads(row.permissions or "[]")
            if "recognition.give" not in current:
                bind.execute(roles.update().where(roles.c.id == row.id).values(permissions=current + ["recognition.give"]))


def downgrade() -> None:
    op.drop_column('company_settings', 'weekly_report_enabled')
    op.drop_table('recognitions')
