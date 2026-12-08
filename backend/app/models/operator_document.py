
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class OperatorDocument(Base):

    __tablename__ = "operator_documents"

    __table_args__ = (
        ForeignKeyConstraint(
            ["operator_id", "uploaded_by_user_id"],
            ["operators.id", "operators.primary_owner_id"],
            ondelete="RESTRICT",
            name="fk_operator_document_primary_owner",
        ),

        ForeignKeyConstraint(
            ["reviewed_by_admin_id", "reviewer_account_type"],
            ["users.id", "users.account_type"],
            ondelete="RESTRICT",
            name="fk_operator_document_reviewer_admin",
        ),

        CheckConstraint(
            "verification_status IN ('PENDING', 'VERIFIED', 'REJECTED')",
            name="ck_operator_document_status",
        ),

        CheckConstraint(
            "reviewer_account_type = 'ADMIN'",
            name="ck_operator_document_reviewer_account_type",
        ),

        CheckConstraint(
            """
            (verification_status = 'PENDING'
                AND reviewed_by_admin_id IS NULL
                AND reviewed_at IS NULL
                AND rejection_reason IS NULL)
            OR
            (verification_status = 'VERIFIED'
                AND reviewed_by_admin_id IS NOT NULL
                AND reviewed_at IS NOT NULL
                AND rejection_reason IS NULL)
            OR
            (verification_status = 'REJECTED'
                AND reviewed_by_admin_id IS NOT NULL
                AND reviewed_at IS NOT NULL
                AND rejection_reason IS NOT NULL
                AND length(trim(rejection_reason)) > 0)
            """,
            name="ck_operator_document_review_consistency",
        ),

        CheckConstraint(
            "operator_id > 0 AND uploaded_by_user_id > 0",
            name="ck_operator_document_positive_ids",
        ),
        CheckConstraint(
            "reviewed_by_admin_id IS NULL OR reviewed_by_admin_id > 0",
            name="ck_operator_document_reviewer_positive",
        ),

        CheckConstraint(
            "length(trim(document_type)) > 0",
            name="ck_operator_document_type_not_empty",
        ),

        CheckConstraint(
            "length(trim(storage_key)) > 0",
            name="ck_operator_document_storage_key_not_empty",
        ),

        Index(
            "ix_operator_document_operator",
            "operator_id",
        ),

        Index(
            "ix_operator_document_status",
            "verification_status",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    operator_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    uploaded_by_user_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    document_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    storage_key: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    verification_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PENDING",
        server_default="PENDING",
    )

    reviewed_by_admin_id: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    reviewer_account_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="ADMIN",
        server_default="ADMIN",
    )

    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )

    rejection_reason: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )
