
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


class SeatLock(Base):
    __tablename__ = "seat_locks"

    __table_args__ = (
        ForeignKeyConstraint(
            ["inventory_id", "trip_id"],
            ["trip_seat_inventory.id", "trip_seat_inventory.trip_id"],
            name="fk_seat_lock_inventory_trip",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["boarding_trip_stop_id", "trip_id"],
            ["trip_stops.id", "trip_stops.trip_id"],
            name="fk_seat_lock_boarding_trip_stop",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["dropping_trip_stop_id", "trip_id"],
            ["trip_stops.id", "trip_stops.trip_id"],
            name="fk_seat_lock_dropping_trip_stop",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('HELD', 'CONVERTED', 'EXPIRED', 'RELEASED')",
            name="ck_seat_lock_status",
        ),
        CheckConstraint(
            "dropping_trip_stop_id != boarding_trip_stop_id",
            name="ck_seat_lock_different_stops",
        ),
        CheckConstraint(
            "expires_at > created_at",
            name="ck_seat_lock_expiry_after_creation",
        ),
        CheckConstraint(
            "inventory_id > 0 AND trip_id > 0 "
            "AND boarding_trip_stop_id > 0 "
            "AND dropping_trip_stop_id > 0",
            name="ck_seat_lock_positive_ids",
        ),
        UniqueConstraint(
            "lock_token",
            name="uq_seat_lock_token",
        ),
        Index(
            "ix_seat_lock_inventory_status_expiry",
            "inventory_id",
            "status",
            "expires_at",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    inventory_id: Mapped[int] = mapped_column(Integer, nullable=False)
    trip_id: Mapped[int] = mapped_column(Integer, nullable=False)
    boarding_trip_stop_id: Mapped[int] = mapped_column(Integer, nullable=False)
    dropping_trip_stop_id: Mapped[int] = mapped_column(Integer, nullable=False)

    lock_token: Mapped[str] = mapped_column(String(100), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="HELD",
        server_default="HELD",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )
