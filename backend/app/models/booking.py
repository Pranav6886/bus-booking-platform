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


class Booking(Base):
    __tablename__ = "bookings"

    __table_args__ = (
        UniqueConstraint(
            "booking_reference",
            name="uq_booking_reference",
        ),
        UniqueConstraint(
            "id",
            "trip_id",
            name="uq_booking_id_trip_id",
        ),
        
        CheckConstraint(
            "status IN ('PENDING', 'CONFIRMED', 'CANCELLED', 'COMPLETED', 'FAILED')",
            name="ck_booking_status",
        ),
        CheckConstraint(
            "total_fare >= 0",
            name="ck_booking_total_fare",
        ),
        CheckConstraint(
            "customer_id > 0 AND trip_id > 0",
            name="ck_booking_positive_ids",
        ),
        CheckConstraint(
            "length(trim(booking_reference)) > 0",
            name="ck_booking_reference_not_empty",
        ),
        CheckConstraint(
            "currency = 'INR'",
            name="ck_booking_currency",
        ),
        Index(
            "ix_booking_customer_created",
            "customer_id",
            "created_at",
        ),
        Index(
            "ix_booking_trip_status",
            "trip_id",
            "status",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    customer_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    trip_id: Mapped[int] = mapped_column(
        ForeignKey("trips.id", ondelete="RESTRICT"),
        nullable=False,
    )

    booking_reference: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PENDING",
        server_default="PENDING",
    )

    total_fare: Mapped[Decimal] = mapped_column(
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