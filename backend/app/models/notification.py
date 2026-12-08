from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class Notification(Base):

    __tablename__ = "notifications"

    __table_args__ = (
        CheckConstraint(
            "channel IN ('EMAIL', 'SMS', 'IN_APP')",
            name="ck_notification_channel",
        ),
        CheckConstraint(
            "status IN ('PENDING', 'SENT', 'FAILED', 'READ')",
            name="ck_notification_status",
        ),
        CheckConstraint(
            "length(trim(notification_type)) > 0",
            name="ck_notification_type_not_empty",
        ),
        CheckConstraint(
            "length(trim(title)) > 0",
            name="ck_notification_title_not_empty",
        ),
        CheckConstraint(
            "length(trim(message)) > 0",
            name="ck_notification_message_not_empty",
        ),
        CheckConstraint(
            "(status IN ('SENT', 'READ') AND sent_at IS NOT NULL) "
            "OR (status IN ('PENDING', 'FAILED') AND sent_at IS NULL)",
            name="ck_notification_sent_timestamp",
        ),
        CheckConstraint(
            "(status = 'READ' AND read_at IS NOT NULL) "
            "OR (status != 'READ' AND read_at IS NULL)",
            name="ck_notification_read_timestamp",
        ),
        Index(
            "ix_notification_user_created",
            "user_id",
            "created_at",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    notification_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    channel: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    title: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    message: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    payload: Mapped[dict[str, Any] | None] = mapped_column(
        JSON,
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PENDING",
        server_default="PENDING",
    )

    sent_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )

    read_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )