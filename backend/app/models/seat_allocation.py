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
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class SeatAllocation(Base):
    __tablename__ = "seat_allocations"

    __table_args__ = (
        ForeignKeyConstraint(
            ["booking_segment_id", "trip_id", "bus_seat_id"],
            [
                "booking_segments.id",
                "booking_segments.trip_id",
                "booking_segments.bus_seat_id",
            ],
            name="fk_allocation_booking_segment_trip_seat",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["inventory_id", "trip_id", "bus_seat_id"],
            [
                "trip_seat_inventory.id",
                "trip_seat_inventory.trip_id",
                "trip_seat_inventory.bus_seat_id",
            ],
            name="fk_allocation_inventory_trip_seat",
            ondelete="RESTRICT",
        ),
        
        CheckConstraint(
            "booking_segment_id > 0 AND inventory_id > 0 "
            "AND trip_id > 0 AND bus_seat_id > 0",
            name="ck_seat_allocation_positive_ids",
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'RELEASED', 'CANCELLED')",
            name="ck_seat_allocation_status",
        ),
        CheckConstraint(
            "(status = 'ACTIVE' AND released_at IS NULL) OR "
            "(status IN ('RELEASED', 'CANCELLED') AND released_at IS NOT NULL)",
            name="ck_seat_allocation_release_timestamp",
        ),
        UniqueConstraint(
            "booking_segment_id",
            name="uq_seat_allocation_booking_segment",
        ),
        Index(
            "ix_seat_allocation_trip_seat_status",
            "trip_id",
            "bus_seat_id",
            "status",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    booking_segment_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    inventory_id: Mapped[int] = mapped_column(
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

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="ACTIVE",
        server_default="ACTIVE",
    )

    allocated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )

    released_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )