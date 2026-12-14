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
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class BookingCancellation(Base):

    __tablename__ = "booking_cancellations"

    __table_args__ = (
        CheckConstraint(
            "status IN ('REQUESTED', 'PROCESSING', 'COMPLETED', 'REJECTED')",
            name="ck_booking_cancellation_status",
        ),
        CheckConstraint(
            "original_fare >= 0",
            name="ck_cancellation_original_fare",
        ),
        CheckConstraint(
            "cancellation_charge >= 0 "
            "AND cancellation_charge <= original_fare",
            name="ck_cancellation_charge",
        ),
        CheckConstraint(
            "estimated_refund >= 0 "
            "AND estimated_refund <= original_fare",
            name="ck_cancellation_estimated_refund",
        ),
        CheckConstraint(
            "estimated_refund = original_fare - cancellation_charge",
            name="ck_cancellation_refund_calculation",
        ),
        CheckConstraint(
            "actual_refund IS NULL OR "
            "(actual_refund >= 0 AND actual_refund <= estimated_refund)",
            name="ck_cancellation_actual_refund",
        ),
        CheckConstraint(
            "reason IS NULL OR length(trim(reason)) > 0",
            name="ck_cancellation_reason_not_empty",
        ),
        CheckConstraint(
            "currency = 'INR'",
            name="ck_cancellation_currency",
        ),
        CheckConstraint(
            "(status IN ('COMPLETED', 'REJECTED') AND processed_at IS NOT NULL) "
            "OR (status IN ('REQUESTED', 'PROCESSING') AND processed_at IS NULL)",
            name="ck_cancellation_processed_timestamp",
        ),
        CheckConstraint(
            "booking_segment_id > 0 AND (initiated_by IS NULL OR initiated_by > 0)",
            name="ck_cancellation_positive_ids",
        ),
        Index(
            "ix_cancellation_booking_segment",
            "booking_segment_id",
        ),
        Index(
            "ix_cancellation_initiated_by",
            "initiated_by",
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
        unique=True,
    )

    initiated_by: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    original_fare: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
    )

    cancellation_charge: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
    )

    estimated_refund: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
    )

    actual_refund: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2),
        nullable=True,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="INR",
        server_default="INR",
    )

    reason: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="REQUESTED",
        server_default="REQUESTED",
    )

    requested_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )

    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )
