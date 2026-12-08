
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class Operator(Base):

    __tablename__ = "operators"

    __table_args__ = (
        UniqueConstraint(
            "company_name",
            name="uq_operator_company_name",
        ),
        UniqueConstraint(
            "registration_number",
            name="uq_operator_registration_number",
        ),
        UniqueConstraint(
            "id",
            "primary_owner_id",
            name="uq_operator_id_primary_owner",
        ),
        ForeignKeyConstraint(
            ["primary_owner_id", "owner_account_type"],
            ["users.id", "users.account_type"],
            ondelete="RESTRICT",
            name="fk_operator_owner_account_type",
        ),
        CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED', 'SUSPENDED')",
            name="ck_operator_status",
        ),
        CheckConstraint(
            "owner_account_type = 'OPERATOR'",
            name="ck_operator_owner_account_type",
        ),
        CheckConstraint(
            "primary_owner_id > 0",
            name="ck_operator_owner_positive",
        ),
        
        CheckConstraint(
            "length(trim(company_name)) > 0",
            name="ck_operator_company_name_not_empty",
        ),
        CheckConstraint(
            "legal_name IS NULL OR length(trim(legal_name)) > 0",
            name="ck_operator_legal_name_not_empty",
        ),
        CheckConstraint(
            "registration_number IS NULL OR "
            "length(trim(registration_number)) > 0",
            name="ck_operator_registration_not_empty",
        ),
        Index(
            "ix_operator_status",
            "status",
        ),
        Index(
            "ix_operators_primary_owner_id",
            "primary_owner_id",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    primary_owner_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    owner_account_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="OPERATOR",
        server_default="OPERATOR",
    )

    company_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    legal_name: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
    )

    registration_number: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PENDING",
        server_default="PENDING",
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

    primary_owner = relationship("User")
