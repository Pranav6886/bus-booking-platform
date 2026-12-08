
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class TripSeatInventory(Base):
    __tablename__ = "trip_seat_inventory"

    __table_args__ = (
        ForeignKeyConstraint(
            ["trip_id", "bus_id"],
            ["trips.id", "trips.bus_id"],
            name="fk_inventory_trip_bus",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["bus_id", "bus_seat_id"],
            ["bus_seats.bus_id", "bus_seats.id"],
            name="fk_inventory_bus_seat",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "trip_id",
            "bus_seat_id",
            name="uq_trip_seat_inventory",
        ),
        UniqueConstraint(
            "id",
            "trip_id",
            name="uq_inventory_id_trip_id",
        ),
        UniqueConstraint(
            "id",
            "trip_id",
            "bus_seat_id",
            name="uq_inventory_trip_seat_reference",
        ),
        CheckConstraint(
            "trip_id > 0 AND bus_id > 0 AND bus_seat_id > 0",
            name="ck_inventory_positive_ids",
        ),
        Index(
            "ix_inventory_bus_seat",
            "bus_id",
            "bus_seat_id",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    trip_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    bus_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    bus_seat_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )
