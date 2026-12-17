"""phase 4.1 efficiency scores and score rules

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-17 10:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0011'
down_revision: str | None = '0010'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'score_rules',
        sa.Column('effective_from', sa.Date(), nullable=False),
        sa.Column('weight_attendance', sa.Integer(), nullable=False),
        sa.Column('weight_active', sa.Integer(), nullable=False),
        sa.Column('weight_posture', sa.Integer(), nullable=False),
        sa.Column('weight_tasks', sa.Integer(), nullable=False),
        sa.Column('band_excellent', sa.Float(), nullable=False),
        sa.Column('band_good', sa.Float(), nullable=False),
        sa.Column('band_needs_improvement', sa.Float(), nullable=False),
        sa.Column('low_performer_below', sa.Float(), nullable=False),
        sa.Column('goal_score', sa.Float(), nullable=False),
        sa.Column('created_by_id', sa.Uuid(), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['created_by_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_score_rules_effective_from', 'score_rules', ['effective_from'], unique=True)
    op.create_table(
        'daily_scores',
        sa.Column('employee_id', sa.Uuid(), nullable=False),
        sa.Column('branch_id', sa.Uuid(), nullable=False),
        sa.Column('work_date', sa.Date(), nullable=False),
        sa.Column('score', sa.Float(), nullable=False),
        sa.Column('band', sa.String(length=20), nullable=False),
        sa.Column('attendance', sa.Float(), nullable=True),
        sa.Column('active', sa.Float(), nullable=True),
        sa.Column('posture', sa.Float(), nullable=True),
        sa.Column('tasks', sa.Float(), nullable=True),
        sa.Column('weights', sa.JSON(), nullable=False),
        sa.Column('reasons', sa.JSON(), nullable=False),
        sa.Column('facts', sa.JSON(), nullable=False),
        sa.Column('camera_coverage', sa.Float(), nullable=False),
        sa.Column('is_final', sa.Boolean(), nullable=False),
        sa.Column('rule_id', sa.Uuid(), nullable=True),
        sa.Column('computed_at', sa.DateTime(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(['employee_id'], ['employees.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['rule_id'], ['score_rules.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('employee_id', 'work_date', name='uq_daily_scores_employee_date'),
    )
    op.create_index('ix_daily_scores_employee_id', 'daily_scores', ['employee_id'])
    op.create_index('ix_daily_scores_branch_id', 'daily_scores', ['branch_id'])
    op.create_index('ix_daily_scores_work_date', 'daily_scores', ['work_date'])


def downgrade() -> None:
    for name in ('work_date', 'branch_id', 'employee_id'):
        op.drop_index(f'ix_daily_scores_{name}', table_name='daily_scores')
    op.drop_table('daily_scores')
    op.drop_index('ix_score_rules_effective_from', table_name='score_rules')
    op.drop_table('score_rules')
