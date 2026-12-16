"""phase 3.5 AI threshold profiles (POST-04)

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-16 23:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0010'
down_revision: str | None = '0009'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'threshold_profiles',
        sa.Column('name', sa.String(length=60), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('is_default', sa.Boolean(), nullable=False),
        sa.Column('max_neck_deg', sa.Float(), nullable=False),
        sa.Column('max_torso_lean_deg', sa.Float(), nullable=False),
        sa.Column('max_shoulder_tilt_deg', sa.Float(), nullable=False),
        sa.Column('movement_limit', sa.Float(), nullable=False),
        sa.Column('idle_after_minutes', sa.Integer(), nullable=False),
        sa.Column('inactive_after_minutes', sa.Integer(), nullable=False),
        sa.Column('positions', sa.JSON(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name'),
    )
    with op.batch_alter_table('departments') as batch:
        batch.add_column(sa.Column('threshold_profile_id', sa.Uuid(), nullable=True))
        batch.create_foreign_key('fk_departments_threshold_profile', 'threshold_profiles', ['threshold_profile_id'], ['id'], ondelete='SET NULL')


def downgrade() -> None:
    with op.batch_alter_table('departments') as batch:
        batch.drop_constraint('fk_departments_threshold_profile', type_='foreignkey')
        batch.drop_column('threshold_profile_id')
    op.drop_table('threshold_profiles')
