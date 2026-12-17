"""one still picture per camera for drawing zones

Revision ID: 0020
Revises: 0019
Create Date: 2026-12-18 14:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0020'
down_revision: str | None = '0019'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'camera_snapshots',
        sa.Column('camera_id', sa.Uuid(), nullable=False),
        sa.Column('image', sa.LargeBinary(), nullable=False),
        sa.Column('taken_at', sa.DateTime(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['camera_id'], ['cameras.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('camera_id'),
    )
    with op.batch_alter_table('cameras') as batch:
        batch.add_column(sa.Column('snapshot_requested_at', sa.DateTime(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('cameras') as batch:
        batch.drop_column('snapshot_requested_at')
    op.drop_table('camera_snapshots')
