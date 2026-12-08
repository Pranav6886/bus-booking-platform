
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class OperatorApproval(Base):

    __tablename__ = "operator_approvals"

    __table_args__ = (
        ForeignKeyConstraint(
            ["admin_id", "admin_account_type"],
            ["users.id", "users.account_type"],
            ondelete="RESTRICT",
            name="fk_operator_approval_admin_account_type",
        ),

        CheckConstraint(
            "admin_account_type = 'ADMIN'",
            name="ck_operator_approval_admin_account_type",
        ),

        CheckConstraint(
            "decision IN ('APPROVED', 'REJECTED', 'SUSPENDED')",
            name="ck_operator_approval_decision",
        ),

        CheckConstraint(
            "operator_id > 0 AND admin_id > 0",
            name="ck_operator_approval_positive_ids",
        ),

        CheckConstraint(
            "remarks IS NULL OR length(trim(remarks)) > 0",
            name="ck_operator_approval_remarks_not_empty",
        ),

        Index(
            "ix_operator_approval_history",
            "operator_id",
            "decided_at",
        ),

        Index(
            "ix_operator_approvals_admin_id",
            "admin_id",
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
    )

    admin_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    admin_account_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="ADMIN",
        server_default="ADMIN",
    )

    decision: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    remarks: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    decided_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )
