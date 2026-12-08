
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class User(Base):

    __tablename__ = "users"

    __table_args__ = (
        UniqueConstraint("email", name="uq_user_email"),
        UniqueConstraint("mobile_number", name="uq_user_mobile_number"),
        UniqueConstraint(
            "id",
            "account_type",
            name="uq_user_id_account_type",
        ),
        CheckConstraint(
            "length(trim(first_name)) > 0",
            name="ck_user_first_name_not_empty",
        ),
        CheckConstraint(
            "length(trim(last_name)) > 0",
            name="ck_user_last_name_not_empty",
        ),
        CheckConstraint(
            "email IS NOT NULL OR mobile_number IS NOT NULL",
            name="ck_user_email_or_mobile",
        ),
        CheckConstraint(
            "email IS NULL OR length(trim(email)) > 0",
            name="ck_user_email_not_empty",
        ),
        CheckConstraint(
            "mobile_number IS NULL OR length(trim(mobile_number)) > 0",
            name="ck_user_mobile_not_empty",
        ),
        CheckConstraint(
            "account_type IN ('CUSTOMER', 'OPERATOR', 'ADMIN')",
            name="ck_user_account_type",
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'INACTIVE', 'BLOCKED')",
            name="ck_user_status",
        ),
        CheckConstraint(
            "password_hash IS NULL OR length(trim(password_hash)) > 0",
            name="ck_user_password_hash_not_empty",
        ),
        CheckConstraint(
            "account_type = 'CUSTOMER' OR password_hash IS NOT NULL",
            name="ck_user_staff_password_required",
        ),
        CheckConstraint(
            "email IS NOT NULL OR email_verified_at IS NULL",
            name="ck_user_email_verification",
        ),
        CheckConstraint(
            "mobile_number IS NOT NULL OR mobile_verified_at IS NULL",
            name="ck_user_mobile_verification",
        ),
        Index(
            "ix_user_account_type_status",
            "account_type",
            "status",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    first_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    last_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    account_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    email: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    mobile_number: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    password_hash: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    email_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )

    mobile_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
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
