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


class Payment(Base):

    __tablename__ = "payments"

    __table_args__ = (
        UniqueConstraint(
            "razorpay_order_id",
            name="uq_payment_razorpay_order",
        ),
        UniqueConstraint(
            "razorpay_payment_id",
            name="uq_payment_razorpay_payment",
        ),
        CheckConstraint(
            "status IN ('CREATED', 'PENDING', 'SUCCESS', "
            "'FAILED', 'PARTIALLY_REFUNDED', 'REFUNDED')",
            name="ck_payment_status",
        ),
        CheckConstraint(
            "amount > 0",
            name="ck_payment_amount_positive",
        ),
        CheckConstraint(
            "booking_id > 0",
            name="ck_payment_booking_id_positive",
        ),
        CheckConstraint(
            "currency = 'INR'",
            name="ck_payment_currency",
        ),
        CheckConstraint(
            "razorpay_order_id IS NULL OR "
            "length(trim(razorpay_order_id)) > 0",
            name="ck_payment_order_id_not_empty",
        ),
        CheckConstraint(
            "razorpay_payment_id IS NULL OR "
            "length(trim(razorpay_payment_id)) > 0",
            name="ck_payment_payment_id_not_empty",
        ),
        CheckConstraint(
            "failure_reason IS NULL OR length(trim(failure_reason)) > 0",
            name="ck_payment_failure_reason_not_empty",
        ),
        CheckConstraint(
            "status != 'SUCCESS' OR "
            "(razorpay_order_id IS NOT NULL AND razorpay_payment_id IS NOT NULL)",
            name="ck_payment_success_identifiers",
        ),
        CheckConstraint(
            "(status IN ('CREATED', 'PENDING') AND completed_at IS NULL) "
            "OR (status IN ('SUCCESS', 'FAILED', 'PARTIALLY_REFUNDED', "
            "'REFUNDED') AND completed_at IS NOT NULL)",
            name="ck_payment_completed_timestamp",
        ),
        Index(
            "ix_payment_booking",
            "booking_id",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    booking_id: Mapped[int] = mapped_column(
        ForeignKey("bookings.id", ondelete="RESTRICT"),
        nullable=False,
    )

    razorpay_order_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    razorpay_payment_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    amount: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="INR",
        server_default="INR",
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="CREATED",
        server_default="CREATED",
    )

    failure_reason: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )