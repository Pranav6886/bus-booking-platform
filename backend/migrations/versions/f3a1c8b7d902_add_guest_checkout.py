"""Allow bookings by guests with a private access token.

Revision ID: f3a1c8b7d902
Revises: 28a7f2d90c31
Create Date: 2026-12-14
"""

from alembic import op
import sqlalchemy as sa


revision = "f3a1c8b7d902"
down_revision = "28a7f2d90c31"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint("ck_booking_positive_ids", "bookings", type_="check")
    op.alter_column("bookings", "customer_id", existing_type=sa.Integer(), nullable=True)
    op.add_column("bookings", sa.Column("guest_email", sa.String(length=255), nullable=True))
    op.add_column("bookings", sa.Column("guest_mobile_number", sa.String(length=20), nullable=True))
    op.add_column("bookings", sa.Column("guest_access_token_hash", sa.String(length=64), nullable=True))
    op.create_unique_constraint("uq_booking_guest_access_token_hash", "bookings", ["guest_access_token_hash"])
    op.create_check_constraint(
        "ck_booking_positive_ids",
        "bookings",
        "trip_id > 0 AND (customer_id IS NULL OR customer_id > 0) "
        "AND (customer_id IS NOT NULL OR guest_email IS NOT NULL)",
    )
    op.drop_constraint("ck_cancellation_positive_ids", "booking_cancellations", type_="check")
    op.alter_column("booking_cancellations", "initiated_by", existing_type=sa.Integer(), nullable=True)
    op.create_check_constraint(
        "ck_cancellation_positive_ids",
        "booking_cancellations",
        "booking_segment_id > 0 AND (initiated_by IS NULL OR initiated_by > 0)",
    )


def downgrade():
    # Existing guest reservations must remain readable if a rollback is requested.
    pass
