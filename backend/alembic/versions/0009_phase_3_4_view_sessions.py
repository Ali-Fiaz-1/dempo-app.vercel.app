"""phase 3.4 live screen and webcam viewing sessions

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-15 19:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0009'
down_revision: str | None = '0008'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'view_sessions',
        sa.Column('viewer_id', sa.Uuid(), nullable=True),
        sa.Column('target_user_id', sa.Uuid(), nullable=False),
        sa.Column('employee_id', sa.Uuid(), nullable=False),
        sa.Column('kind', sa.String(length=10), nullable=False),
        sa.Column('status', sa.String(length=12), nullable=False),
        sa.Column('signals', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('accepted_at', sa.DateTime(), nullable=True),
        sa.Column('ended_at', sa.DateTime(), nullable=True),
        sa.Column('ended_reason', sa.String(length=30), nullable=True),
        sa.Column('viewer_ping_at', sa.DateTime(), nullable=True),
        sa.Column('target_ping_at', sa.DateTime(), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(['viewer_id'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['target_user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['employee_id'], ['employees.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_view_sessions_viewer_id', 'view_sessions', ['viewer_id'])
    op.create_index('ix_view_sessions_target_user_id', 'view_sessions', ['target_user_id'])
    op.create_index('ix_view_sessions_employee_id', 'view_sessions', ['employee_id'])
    op.create_index('ix_view_sessions_status', 'view_sessions', ['status'])
    op.create_index('ix_view_sessions_created_at', 'view_sessions', ['created_at'])


def downgrade() -> None:
    for name in ('created_at', 'status', 'employee_id', 'target_user_id', 'viewer_id'):
        op.drop_index(f'ix_view_sessions_{name}', table_name='view_sessions')
    op.drop_table('view_sessions')
