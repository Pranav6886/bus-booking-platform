
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class RouteFare(Base):
    __tablename__ = "route_fares"

    __table_args__ = (
        ForeignKeyConstraint(
            ["route_id", "boarding_route_stop_id"],
            ["route_stops.route_id", "route_stops.id"],
            name="fk_route_fare_boarding_stop",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["route_id", "dropping_route_stop_id"],
            ["route_stops.route_id", "route_stops.id"],
            name="fk_route_fare_dropping_stop",
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "route_id",
            "boarding_route_stop_id",
            "dropping_route_stop_id",
            name="uq_route_fare_combination",
        ),
        CheckConstraint(
            "boarding_route_stop_id != dropping_route_stop_id",
            name="ck_route_fare_different_stops",
        ),
        CheckConstraint(
            "fare_amount > 0",
            name="ck_route_fare_positive",
        ),
        CheckConstraint(
            "currency = 'INR'",
            name="ck_route_fare_currency",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    route_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    boarding_route_stop_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    dropping_route_stop_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    fare_amount: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="INR",
        server_default="INR",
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
