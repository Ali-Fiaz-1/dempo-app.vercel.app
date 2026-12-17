"""team chat, game scores, monthly salary, nickname

Revision ID: 0019
Revises: 0018
Create Date: 2026-12-18 12:00:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0019'
down_revision: str | None = '0018'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'chat_messages',
        sa.Column('channel', sa.String(length=10), nullable=False),
        sa.Column('sender_id', sa.Uuid(), nullable=False),
        sa.Column('branch_id', sa.Uuid(), nullable=True),
        sa.Column('recipient_id', sa.Uuid(), nullable=True),
        sa.Column('body', sa.String(length=1000), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['recipient_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['sender_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_chat_messages_sender_id', 'chat_messages', ['sender_id'])
    op.create_index('ix_chat_messages_recipient_id', 'chat_messages', ['recipient_id'])
    op.create_index('ix_chat_channel_time', 'chat_messages', ['channel', 'branch_id', 'created_at'])
    op.create_table(
        'game_scores',
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('game', sa.String(length=20), nullable=False),
        sa.Column('best', sa.Integer(), nullable=False),
        sa.Column('plays', sa.Integer(), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'game', name='uq_game_scores_user_game'),
    )
    op.create_index('ix_game_scores_user_id', 'game_scores', ['user_id'])
    with op.batch_alter_table('employees') as batch:
        batch.add_column(sa.Column('monthly_salary', sa.Numeric(12, 2), nullable=True))
    with op.batch_alter_table('users') as batch:
        batch.add_column(sa.Column('nickname', sa.String(length=30), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('users') as batch:
        batch.drop_column('nickname')
    with op.batch_alter_table('employees') as batch:
        batch.drop_column('monthly_salary')
    op.drop_index('ix_game_scores_user_id', table_name='game_scores')
    op.drop_table('game_scores')
    op.drop_index('ix_chat_channel_time', table_name='chat_messages')
    op.drop_index('ix_chat_messages_recipient_id', table_name='chat_messages')
    op.drop_index('ix_chat_messages_sender_id', table_name='chat_messages')
    op.drop_table('chat_messages')
