"""manual_upi_verification_fields

Revision ID: c4d9a21f6e3b
Revises: 8b1e03f7732f
Create Date: 2026-12-10 10:35:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c4d9a21f6e3b"
down_revision: Union[str, None] = "8b1e03f7732f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("payment_attempts", sa.Column("submitted_utr_raw", sa.String(length=120), nullable=True))
    op.add_column("payment_attempts", sa.Column("submitted_utr_normalized", sa.String(length=80), nullable=True))
    op.add_column(
        "payment_attempts",
        sa.Column("acknowledged_by_student", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "payment_attempts",
        sa.Column("verification_deadline_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("payment_attempts", sa.Column("hold_reason", sa.Text(), nullable=True))
    op.add_column(
        "payment_attempts",
        sa.Column("is_late_payment", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "payment_attempts",
        sa.Column("utr_submission_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "payment_attempts",
        sa.Column("duplicate_utr_flagged", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index(
        op.f("ix_payment_attempts_submitted_utr_normalized"),
        "payment_attempts",
        ["submitted_utr_normalized"],
        unique=False,
    )

    with op.batch_alter_table("merchant_transactions") as batch_op:
        batch_op.alter_column("import_batch_id", existing_type=sa.Uuid(), nullable=True)
        batch_op.add_column(sa.Column("source", sa.String(length=24), nullable=False, server_default="CSV"))
        batch_op.add_column(sa.Column("verification_evidence_ref", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("created_by", sa.Uuid(), nullable=True))

    op.add_column("payment_verifications", sa.Column("verified_amount_paise", sa.Integer(), nullable=True))
    op.add_column(
        "payment_verifications",
        sa.Column("verification_source", sa.String(length=32), nullable=False, server_default="CSV"),
    )


def downgrade() -> None:
    op.drop_column("payment_verifications", "verification_source")
    op.drop_column("payment_verifications", "verified_amount_paise")

    with op.batch_alter_table("merchant_transactions") as batch_op:
        batch_op.drop_column("created_by")
        batch_op.drop_column("verification_evidence_ref")
        batch_op.drop_column("source")
        batch_op.alter_column("import_batch_id", existing_type=sa.Uuid(), nullable=False)

    op.drop_index(op.f("ix_payment_attempts_submitted_utr_normalized"), table_name="payment_attempts")
    op.drop_column("payment_attempts", "duplicate_utr_flagged")
    op.drop_column("payment_attempts", "utr_submission_count")
    op.drop_column("payment_attempts", "is_late_payment")
    op.drop_column("payment_attempts", "hold_reason")
    op.drop_column("payment_attempts", "verification_deadline_at")
    op.drop_column("payment_attempts", "acknowledged_by_student")
    op.drop_column("payment_attempts", "submitted_utr_normalized")
    op.drop_column("payment_attempts", "submitted_utr_raw")
