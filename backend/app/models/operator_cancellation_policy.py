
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


class OperatorCancellationPolicy(Base):

    __tablename__ = "operator_cancellation_policies"

    __table_args__ = (
        UniqueConstraint(
            "operator_id",
            "policy_name",
            name="uq_operator_cancellation_policy",
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'INACTIVE')",
            name="ck_cancellation_policy_status",
        ),
        CheckConstraint(
            "operator_id > 0",
            name="ck_cancellation_policy_operator_id_positive",
        ),
        CheckConstraint(
            "length(trim(policy_name)) > 0",
            name="ck_cancellation_policy_name_not_empty",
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

    policy_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="ACTIVE",
        server_default="ACTIVE",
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
