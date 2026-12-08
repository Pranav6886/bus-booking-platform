from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class BookingSegment(Base):
    __tablename__ = "booking_segments"

    __table_args__ = (
        
        CheckConstraint(
            "booking_id > 0 AND passenger_id > 0 AND trip_id > 0 "
            "AND bus_seat_id > 0 AND boarding_trip_stop_id > 0 "
            "AND dropping_trip_stop_id > 0",
            name="ck_booking_segment_positive_ids",
        ),
        CheckConstraint(
            "status IN ('PENDING', 'CONFIRMED', 'CANCELLED', 'COMPLETED')",
            name="ck_booking_segment_status",
        ),
        CheckConstraint(
            "fare_amount > 0",
            name="ck_booking_segment_fare",
        ),
        CheckConstraint(
            "currency = 'INR'",
            name="ck_booking_segment_currency",
        ),
        CheckConstraint(
            "boarding_trip_stop_id != dropping_trip_stop_id",
            name="ck_booking_segment_different_stops",
        ),

        UniqueConstraint(
            "id",
            "trip_id",
            name="uq_booking_segment_id_trip_id",
        ),
        UniqueConstraint(
            "id",
            "trip_id",
            "bus_seat_id",
            name="uq_booking_segment_trip_seat",
        ),

        ForeignKeyConstraint(
            ["booking_id", "trip_id"],
            ["bookings.id", "bookings.trip_id"],
            name="fk_booking_segment_booking_trip",
            ondelete="RESTRICT",
        ),

        ForeignKeyConstraint(
            ["passenger_id", "booking_id"],
            ["booking_passengers.id", "booking_passengers.booking_id"],
            name="fk_booking_segment_passenger_booking",
            ondelete="RESTRICT",
        ),

        ForeignKeyConstraint(
            ["boarding_trip_stop_id", "trip_id"],
            ["trip_stops.id", "trip_stops.trip_id"],
            name="fk_booking_segment_boarding_trip_stop",
            ondelete="RESTRICT",
        ),

        ForeignKeyConstraint(
            ["dropping_trip_stop_id", "trip_id"],
            ["trip_stops.id", "trip_stops.trip_id"],
            name="fk_booking_segment_dropping_trip_stop",
            ondelete="RESTRICT",
        ),

        ForeignKeyConstraint(
            ["trip_id", "bus_seat_id"],
            ["trip_seat_inventory.trip_id", "trip_seat_inventory.bus_seat_id"],
            name="fk_booking_segment_trip_seat_inventory",
            ondelete="RESTRICT",
        ),

        Index(
            "ix_booking_segment_booking_status",
            "booking_id",
            "status",
        ),
        Index(
            "ix_booking_segment_trip_status",
            "trip_id",
            "status",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    booking_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    passenger_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    trip_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    bus_seat_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    boarding_trip_stop_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    dropping_trip_stop_id: Mapped[int] = mapped_column(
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