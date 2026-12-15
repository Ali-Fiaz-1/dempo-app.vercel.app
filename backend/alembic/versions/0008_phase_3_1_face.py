"""phase 3.1 face codes, liveness challenges and the branch face rule

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-15 17:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0008'
down_revision: str | None = '0007'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'face_profiles',
        sa.Column('employee_id', sa.Uuid(), nullable=False),
        sa.Column('encoding_encrypted', sa.Text(), nullable=False),
        sa.Column('samples', sa.Integer(), nullable=False),
        sa.Column('enrolled_by_id', sa.Uuid(), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['employee_id'], ['employees.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['enrolled_by_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_face_profiles_employee_id', 'face_profiles', ['employee_id'], unique=True)
    op.create_table(
        'face_challenges',
        sa.Column('employee_id', sa.Uuid(), nullable=True),
        sa.Column('action', sa.String(length=20), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('used_at', sa.DateTime(), nullable=True),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(['employee_id'], ['employees.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_face_challenges_employee_id', 'face_challenges', ['employee_id'])
    with op.batch_alter_table('branches', schema=None) as batch_op:
        batch_op.add_column(sa.Column('face_mode', sa.String(length=20), nullable=False, server_default='button'))


def downgrade() -> None:
    with op.batch_alter_table('branches', schema=None) as batch_op:
        batch_op.drop_column('face_mode')
    op.drop_index('ix_face_challenges_employee_id', table_name='face_challenges')
    op.drop_table('face_challenges')
    op.drop_index('ix_face_profiles_employee_id', table_name='face_profiles')
    op.drop_table('face_profiles')
