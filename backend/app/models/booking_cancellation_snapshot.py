from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class BookingCancellationSnapshot(Base):

    __tablename__ = "booking_cancellation_snapshots"

    __table_args__ = (
        UniqueConstraint(
            "booking_segment_id",
            "min_hours_before_departure",
            "max_hours_before_departure",
            name="uq_booking_cancellation_snapshot_slab",
        ),
        CheckConstraint(
            "booking_segment_id > 0",
            name="ck_snapshot_booking_segment_positive",
        ),
        CheckConstraint(
            "length(trim(policy_name)) > 0",
            name="ck_snapshot_policy_name_not_empty",
        ),
        CheckConstraint(
            "min_hours_before_departure >= 0",
            name="ck_snapshot_min_hours",
        ),
        CheckConstraint(
            "max_hours_before_departure IS NULL OR "
            "max_hours_before_departure > min_hours_before_departure",
            name="ck_snapshot_max_hours",
        ),
        CheckConstraint(
            "charge_percentage >= 0 AND charge_percentage <= 100",
            name="ck_snapshot_charge_percentage",
        ),
        CheckConstraint(
            "fixed_charge >= 0",
            name="ck_snapshot_fixed_charge",
        ),
        CheckConstraint(
            "currency = 'INR'",
            name="ck_snapshot_currency",
        ),
        Index(
            "ix_cancellation_snapshot_segment",
            "booking_segment_id",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    booking_segment_id: Mapped[int] = mapped_column(
        ForeignKey("booking_segments.id", ondelete="RESTRICT"),
        nullable=False,
    )

    policy_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    min_hours_before_departure: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    max_hours_before_departure: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    charge_percentage: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        nullable=False,
    )

    fixed_charge: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="INR",
        server_default="INR",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )