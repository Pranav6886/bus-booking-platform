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


class Refund(Base):

    __tablename__ = "refunds"

    __table_args__ = (
        UniqueConstraint(
            "razorpay_refund_id",
            name="uq_refund_razorpay_id",
        ),
        CheckConstraint(
            "status IN ('PENDING', 'PROCESSED', 'FAILED')",
            name="ck_refund_status",
        ),
        CheckConstraint(
            "amount > 0",
            name="ck_refund_amount_positive",
        ),
        CheckConstraint(
            "payment_id > 0",
            name="ck_refund_payment_id_positive",
        ),
        CheckConstraint(
            "reason IS NULL OR length(trim(reason)) > 0",
            name="ck_refund_reason_not_empty",
        ),
        CheckConstraint(
            "razorpay_refund_id IS NULL OR "
            "length(trim(razorpay_refund_id)) > 0",
            name="ck_refund_provider_id_not_empty",
        ),
        CheckConstraint(
            "currency = 'INR'",
            name="ck_refund_currency",
        ),
        CheckConstraint(
            "(status = 'PENDING' AND processed_at IS NULL) "
            "OR (status IN ('PROCESSED', 'FAILED') AND processed_at IS NOT NULL)",
            name="ck_refund_processed_timestamp",
        ),
        Index(
            "ix_refund_payment",
            "payment_id",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    payment_id: Mapped[int] = mapped_column(
        ForeignKey("payments.id", ondelete="RESTRICT"),
        nullable=False,
    )

    razorpay_refund_id: Mapped[str | None] = mapped_column(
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
        String(20),
        nullable=False,
        default="PENDING",
        server_default="PENDING",
    )

    reason: Mapped[str | None] = mapped_column(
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

    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )