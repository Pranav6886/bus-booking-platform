from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    JSON,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class PaymentWebhookEvent(Base):

    __tablename__ = "payment_webhook_events"

    __table_args__ = (
        UniqueConstraint(
            "razorpay_event_id",
            name="uq_webhook_razorpay_event",
        ),
        CheckConstraint(
            "status IN ('RECEIVED', 'PROCESSED', 'FAILED')",
            name="ck_webhook_event_status",
        ),
        CheckConstraint(
            "length(trim(razorpay_event_id)) > 0",
            name="ck_webhook_event_id_not_empty",
        ),
        CheckConstraint(
            "length(trim(event_type)) > 0",
            name="ck_webhook_event_type_not_empty",
        ),
        CheckConstraint(
            "processing_error IS NULL OR "
            "length(trim(processing_error)) > 0",
            name="ck_webhook_processing_error_not_empty",
        ),
        
        CheckConstraint(
            "(status = 'RECEIVED' AND processed_at IS NULL) OR "
            "(status IN ('PROCESSED', 'FAILED') AND processed_at IS NOT NULL)",
            name="ck_webhook_event_processed_timestamp",
        ),
        Index(
            "ix_webhook_event_status_received",
            "status",
            "received_at",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    razorpay_event_id: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    event_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    payload: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="RECEIVED",
        server_default="RECEIVED",
    )

    processing_error: Mapped[str | None] = mapped_column(
        String(1000),
        nullable=True,
    )

    received_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )

    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )