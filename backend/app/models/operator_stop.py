
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class OperatorStop(Base):

    __tablename__ = "operator_stops"

    __table_args__ = (
        UniqueConstraint(
            "operator_id",
            "stop_id",
            name="uq_operator_stop",
        ),
        CheckConstraint(
            "approval_status IN ('PENDING', 'APPROVED', 'REJECTED')",
            name="ck_operator_stop_approval_status",
        ),
        CheckConstraint(
            "operator_id > 0 AND stop_id > 0",
            name="ck_operator_stop_positive_ids",
        ),
        CheckConstraint(
            "(approval_status = 'APPROVED' AND approved_at IS NOT NULL) "
            "OR (approval_status != 'APPROVED' AND approved_at IS NULL)",
            name="ck_operator_stop_approval_timestamp",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    operator_id: Mapped[int] = mapped_column(
        ForeignKey("operators.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    stop_id: Mapped[int] = mapped_column(
        ForeignKey("stops.id", ondelete="RESTRICT"),
        nullable=False,
    )

    approval_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PENDING",
        server_default="PENDING",
    )

    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )
