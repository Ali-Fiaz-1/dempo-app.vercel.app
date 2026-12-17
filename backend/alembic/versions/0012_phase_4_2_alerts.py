"""phase 4.2 alerts and alert settings

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-17 14:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0012'
down_revision: str | None = '0011'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SETTINGS = (
    ('alert_inactivity_minutes', sa.Integer(), '15'),
    ('alert_bad_posture_minutes', sa.Integer(), '10'),
    ('alert_score_drop_points', sa.Integer(), '15'),
    ('alert_repeat_minutes', sa.Integer(), '30'),
    ('alert_overwork_minutes', sa.Integer(), '60'),
    ('alert_email_critical', sa.Boolean(), sa.true()),
)


def upgrade() -> None:
    for name, kind, default in SETTINGS:
        op.add_column('company_settings', sa.Column(name, kind, nullable=False, server_default=default))
    op.create_table(
        'alerts',
        sa.Column('kind', sa.String(length=30), nullable=False),
        sa.Column('severity', sa.String(length=10), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('body', sa.Text(), nullable=True),
        sa.Column('employee_id', sa.Uuid(), nullable=True),
        sa.Column('branch_id', sa.Uuid(), nullable=True),
        sa.Column('entity', sa.String(length=30), nullable=True),
        sa.Column('entity_id', sa.String(length=64), nullable=True),
        sa.Column('link', sa.String(length=300), nullable=True),
        sa.Column('dedupe_key', sa.String(length=120), nullable=True),
        sa.Column('triggered_at', sa.DateTime(), nullable=False),
        sa.Column('acknowledged_by_id', sa.Uuid(), nullable=True),
        sa.Column('acknowledged_at', sa.DateTime(), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(['employee_id'], ['employees.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['acknowledged_by_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('dedupe_key'),
    )
    op.create_index('ix_alerts_employee_id', 'alerts', ['employee_id'])
    op.create_index('ix_alerts_branch_id', 'alerts', ['branch_id'])
    op.create_index('ix_alerts_triggered_at', 'alerts', ['triggered_at'])
    op.create_index('ix_alerts_kind_employee_time', 'alerts', ['kind', 'employee_id', 'triggered_at'])


def downgrade() -> None:
    for name in ('ix_alerts_kind_employee_time', 'ix_alerts_triggered_at', 'ix_alerts_branch_id', 'ix_alerts_employee_id'):
        op.drop_index(name, table_name='alerts')
    op.drop_table('alerts')
    for name, _kind, _default in reversed(SETTINGS):
        op.drop_column('company_settings', name)
