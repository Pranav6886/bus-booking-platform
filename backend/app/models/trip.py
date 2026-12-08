from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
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


class Trip(Base):
    __tablename__ = "trips"

    __table_args__ = (
        ForeignKeyConstraint(
            ["operator_id", "route_id"],
            ["routes.operator_id", "routes.id"],
            name="fk_trip_operator_route",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["operator_id", "bus_id"],
            ["buses.operator_id", "buses.id"],
            name="fk_trip_operator_bus",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('SCHEDULED', 'ACTIVE', 'COMPLETED', 'CANCELLED')",
            name="ck_trip_status",
        ),
        CheckConstraint(
            "arrival_datetime > departure_datetime",
            name="ck_trip_arrival_after_departure",
        ),
        CheckConstraint(
            "operator_id > 0 AND route_id > 0 AND bus_id > 0",
            name="ck_trip_positive_ids",
        ),
        UniqueConstraint(
            "operator_id",
            "id",
            name="uq_trip_operator_id",
        ),
        UniqueConstraint(
            "id",
            "route_id",
            name="uq_trip_id_route_id",
        ),
        UniqueConstraint(
            "id",
            "bus_id",
            name="uq_trip_id_bus_id",
        ),
        Index(
            "ix_trip_route_date_status_departure",
            "route_id",
            "service_date",
            "status",
            "departure_datetime",
        ),
        Index(
            "ix_trip_operator_schedule",
            "operator_id",
            "service_date",
            "departure_datetime",
        ),
        Index(
            "ix_trip_bus_schedule",
            "bus_id",
            "departure_datetime",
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

    route_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    bus_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    service_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )

    departure_datetime: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
    )

    arrival_datetime: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="SCHEDULED",
        server_default="SCHEDULED",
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