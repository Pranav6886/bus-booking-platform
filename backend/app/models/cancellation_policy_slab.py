
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class CancellationPolicySlab(Base):

    __tablename__ = "cancellation_policy_slabs"

    __table_args__ = (
        UniqueConstraint(
            "policy_id",
            "min_hours_before_departure",
            "max_hours_before_departure",
            name="uq_cancellation_policy_slab_range",
        ),
        CheckConstraint(
            "policy_id > 0",
            name="ck_cancellation_slab_policy_id_positive",
        ),
        CheckConstraint(
            "min_hours_before_departure >= 0",
            name="ck_cancellation_min_hours",
        ),
        CheckConstraint(
            "max_hours_before_departure IS NULL OR "
            "max_hours_before_departure > min_hours_before_departure",
            name="ck_cancellation_max_hours",
        ),
        CheckConstraint(
            "charge_percentage >= 0 AND charge_percentage <= 100",
            name="ck_cancellation_charge_percentage",
        ),
        CheckConstraint(
            "fixed_charge >= 0",
            name="ck_cancellation_fixed_charge",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    policy_id: Mapped[int] = mapped_column(
        ForeignKey(
            "operator_cancellation_policies.id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )

    min_hours_before_departure: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    max_hours_before_departure: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    charge_percentage: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        nullable=False,
        default=Decimal("0"),
        server_default="0",
    )

    fixed_charge: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        default=Decimal("0"),
        server_default="0",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )
