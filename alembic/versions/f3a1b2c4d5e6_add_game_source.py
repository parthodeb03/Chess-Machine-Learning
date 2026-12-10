"""add game source

Revision ID: f3a1b2c4d5e6
Revises: c8c7d36408a5
Create Date: 2026-12-10 16:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f3a1b2c4d5e6"
down_revision: Union[str, Sequence[str], None] = "c8c7d36408a5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("games", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("source", sa.String(length=20), nullable=False, server_default="ai")
        )
        batch_op.create_index(batch_op.f("ix_games_source"), ["source"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("games", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_games_source"))
        batch_op.drop_column("source")
