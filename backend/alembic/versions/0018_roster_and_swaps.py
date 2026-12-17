"""shift roster and swap requests

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-18 11:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0018'
down_revision: str | None = '0017'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'roster_entries',
        sa.Column('employee_id', sa.Uuid(), nullable=False),
        sa.Column('work_date', sa.Date(), nullable=False),
        sa.Column('shift_id', sa.Uuid(), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['employee_id'], ['employees.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['shift_id'], ['shifts.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('employee_id', 'work_date', name='uq_roster_employee_date'),
    )
    op.create_index('ix_roster_entries_employee_id', 'roster_entries', ['employee_id'])
    op.create_index('ix_roster_entries_work_date', 'roster_entries', ['work_date'])
    op.create_table(
        'swap_requests',
        sa.Column('requester_id', sa.Uuid(), nullable=False),
        sa.Column('partner_id', sa.Uuid(), nullable=False),
        sa.Column('work_date', sa.Date(), nullable=False),
        sa.Column('reason', sa.String(length=300), nullable=True),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('partner_answered_at', sa.DateTime(), nullable=True),
        sa.Column('decided_by_id', sa.Uuid(), nullable=True),
        sa.Column('decided_at', sa.DateTime(), nullable=True),
        sa.Column('decision_comment', sa.String(length=300), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['decided_by_id'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['partner_id'], ['employees.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['requester_id'], ['employees.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_swap_requests_requester_id', 'swap_requests', ['requester_id'])
    op.create_index('ix_swap_requests_partner_id', 'swap_requests', ['partner_id'])
    op.create_index('ix_swap_requests_work_date', 'swap_requests', ['work_date'])


def downgrade() -> None:
    op.drop_index('ix_swap_requests_work_date', table_name='swap_requests')
    op.drop_index('ix_swap_requests_partner_id', table_name='swap_requests')
    op.drop_index('ix_swap_requests_requester_id', table_name='swap_requests')
    op.drop_table('swap_requests')
    op.drop_index('ix_roster_entries_work_date', table_name='roster_entries')
    op.drop_index('ix_roster_entries_employee_id', table_name='roster_entries')
    op.drop_table('roster_entries')
