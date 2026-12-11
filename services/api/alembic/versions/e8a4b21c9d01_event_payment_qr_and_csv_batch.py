"""event_payment_qr_and_csv_batch

Revision ID: e8a4b21c9d01
Revises: c4d9a21f6e3b
Create Date: 2026-12-11 16:08:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e8a4b21c9d01"
down_revision: Union[str, None] = "c4d9a21f6e3b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("events", sa.Column("payment_qr_url", sa.String(length=500), nullable=True))
    op.add_column("events", sa.Column("payment_upi_id", sa.String(length=160), nullable=True))
    op.add_column("events", sa.Column("payment_instructions", sa.Text(), nullable=True))
    op.add_column("bank_import_batches", sa.Column("event_id", sa.Uuid(), nullable=True))
    op.create_index("ix_bank_import_batches_event_id", "bank_import_batches", ["event_id"], unique=False)
    op.create_foreign_key(
        "fk_bank_import_batches_event_id_events",
        "bank_import_batches",
        "events",
        ["event_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_bank_import_batches_event_id_events", "bank_import_batches", type_="foreignkey")
    op.drop_index("ix_bank_import_batches_event_id", table_name="bank_import_batches")
    op.drop_column("bank_import_batches", "event_id")
    op.drop_column("events", "payment_instructions")
    op.drop_column("events", "payment_upi_id")
    op.drop_column("events", "payment_qr_url")
