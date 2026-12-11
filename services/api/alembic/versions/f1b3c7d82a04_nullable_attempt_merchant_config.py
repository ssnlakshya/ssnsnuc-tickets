"""nullable_attempt_merchant_config

Revision ID: f1b3c7d82a04
Revises: e8a4b21c9d01
Create Date: 2026-12-11 16:35:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f1b3c7d82a04"
down_revision: Union[str, None] = "e8a4b21c9d01"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("payment_attempts") as batch_op:
        batch_op.alter_column("merchant_config_id", existing_type=sa.Uuid(), nullable=True)


def downgrade() -> None:
    with op.batch_alter_table("payment_attempts") as batch_op:
        batch_op.alter_column("merchant_config_id", existing_type=sa.Uuid(), nullable=False)
