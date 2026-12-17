"""phase 4.3 suggestions and webhooks

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-17 18:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0013'
down_revision: str | None = '0012'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'suggestions',
        sa.Column('rule', sa.Integer(), nullable=False),
        sa.Column('priority', sa.String(length=10), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('evidence', sa.JSON(), nullable=False),
        sa.Column('action', sa.String(length=300), nullable=False),
        sa.Column('employee_id', sa.Uuid(), nullable=True),
        sa.Column('branch_id', sa.Uuid(), nullable=False),
        sa.Column('dedupe_key', sa.String(length=120), nullable=False),
        sa.Column('status', sa.String(length=10), nullable=False),
        sa.Column('note', sa.String(length=500), nullable=True),
        sa.Column('history', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('decided_by_id', sa.Uuid(), nullable=True),
        sa.Column('decided_at', sa.DateTime(), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(['employee_id'], ['employees.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['decided_by_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('dedupe_key'),
    )
    op.create_index('ix_suggestions_rule', 'suggestions', ['rule'])
    op.create_index('ix_suggestions_employee_id', 'suggestions', ['employee_id'])
    op.create_index('ix_suggestions_branch_id', 'suggestions', ['branch_id'])
    op.create_index('ix_suggestions_created_at', 'suggestions', ['created_at'])
    op.create_table(
        'webhooks',
        sa.Column('name', sa.String(length=80), nullable=False),
        sa.Column('url', sa.String(length=500), nullable=False),
        sa.Column('secret', sa.String(length=80), nullable=False),
        sa.Column('events', sa.JSON(), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('last_status', sa.String(length=120), nullable=True),
        sa.Column('last_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    op.drop_table('webhooks')
    op.drop_index('ix_suggestions_created_at', table_name='suggestions')
    op.drop_index('ix_suggestions_branch_id', table_name='suggestions')
    op.drop_index('ix_suggestions_employee_id', table_name='suggestions')
    op.drop_index('ix_suggestions_rule', table_name='suggestions')
    op.drop_table('suggestions')
