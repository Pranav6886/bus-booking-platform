from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class TripStop(Base):
    __tablename__ = "trip_stops"

    __table_args__ = (
        ForeignKeyConstraint(
            ["trip_id", "route_id"],
            ["trips.id", "trips.route_id"],
            name="fk_trip_stop_trip_route",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["route_id", "route_stop_id"],
            ["route_stops.route_id", "route_stops.id"],
            name="fk_trip_stop_route_stop",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "trip_id",
            "stop_sequence",
            name="uq_trip_stop_sequence",
        ),
        UniqueConstraint(
            "trip_id",
            "route_stop_id",
            name="uq_trip_route_stop",
        ),
        UniqueConstraint(
            "id",
            "trip_id",
            name="uq_trip_stop_id_trip_id",
        ),
        CheckConstraint(
            "stop_sequence > 0",
            name="ck_trip_stop_sequence_positive",
        ),
        CheckConstraint(
            "trip_id > 0 AND route_id > 0 AND route_stop_id > 0",
            name="ck_trip_stop_positive_ids",
        ),
        CheckConstraint(
            "arrival_datetime IS NULL OR departure_datetime IS NULL "
            "OR departure_datetime >= arrival_datetime",
            name="ck_trip_stop_time_order",
        ),
        Index(
            "ix_trip_stop_route_stop_trip",
            "route_stop_id",
            "trip_id",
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

    route_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    route_stop_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    stop_sequence: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    arrival_datetime: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )

    departure_datetime: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )