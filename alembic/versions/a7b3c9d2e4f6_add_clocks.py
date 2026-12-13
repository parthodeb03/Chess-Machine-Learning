from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a7b3c9d2e4f6"
down_revision: Union[str, Sequence[str], None] = "f3a1b2c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("games", schema=None) as batch_op:
        batch_op.add_column(sa.Column("white_ms", sa.Integer(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("black_ms", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    with op.batch_alter_table("games", schema=None) as batch_op:
        batch_op.drop_column("black_ms")
        batch_op.drop_column("white_ms")
