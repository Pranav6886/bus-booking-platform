from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class BookingPassenger(Base):
    __tablename__ = "booking_passengers"

    __table_args__ = (
        UniqueConstraint(
            "id",
            "booking_id",
            name="uq_booking_passenger_id_booking_id",
        ),
        CheckConstraint(
            "booking_id > 0",
            name="ck_booking_passenger_booking_id_positive",
        ),
        CheckConstraint(
            "length(trim(passenger_name)) > 0",
            name="ck_booking_passenger_name_not_empty",
        ),
        CheckConstraint(
            "passenger_age IS NULL OR passenger_age BETWEEN 0 AND 120",
            name="ck_booking_passenger_age",
        ),
        CheckConstraint(
            "passenger_gender IS NULL OR passenger_gender IN "
            "('MALE', 'FEMALE', 'OTHER', 'PREFER_NOT_TO_SAY')",
            name="ck_booking_passenger_gender",
        ),
        CheckConstraint(
            "fare_amount > 0",
            name="ck_booking_passenger_fare",
        ),
        Index(
            "ix_booking_passenger_booking",
            "booking_id",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    booking_id: Mapped[int] = mapped_column(
        ForeignKey("bookings.id", ondelete="RESTRICT"),
        nullable=False,
    )

    passenger_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    passenger_age: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    passenger_gender: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    fare_amount: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )