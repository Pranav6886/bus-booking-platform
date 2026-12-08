
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class OperatorStaff(Base):

    __tablename__ = "operator_staff"

    __table_args__ = (
        UniqueConstraint(
            "operator_id",
            "user_id",
            name="uq_operator_staff_member",
        ),

        UniqueConstraint(
            "id",
            "operator_id",
            name="uq_operator_staff_id_operator",
        ),

        ForeignKeyConstraint(
            ["user_id", "account_type"],
            ["users.id", "users.account_type"],
            ondelete="RESTRICT",
            name="fk_operator_staff_user_account_type",
        ),

        ForeignKeyConstraint(
            ["role_id", "scope"],
            ["roles.id", "roles.scope"],
            ondelete="RESTRICT",
            name="fk_operator_staff_role_scope",
        ),

        CheckConstraint(
            "account_type = 'OPERATOR'",
            name="ck_operator_staff_account_type",
        ),

        CheckConstraint(
            "scope = 'OPERATOR'",
            name="ck_operator_staff_role_scope",
        ),

        CheckConstraint(
            "status IN ('ACTIVE', 'INACTIVE')",
            name="ck_operator_staff_status",
        ),

        CheckConstraint(
            "operator_id > 0 AND user_id > 0 AND role_id > 0",
            name="ck_operator_staff_positive_ids",
        ),

        Index(
            "ix_operator_staff_operator_status",
            "operator_id",
            "status",
        ),

        Index(
            "ix_operator_staff_user",
            "user_id",
        ),

        Index(
            "ix_operator_staff_role",
            "role_id",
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

    user_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    account_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="OPERATOR",
        server_default="OPERATOR",
    )

    role_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    scope: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="OPERATOR",
        server_default="OPERATOR",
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
