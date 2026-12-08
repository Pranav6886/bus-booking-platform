from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class Stop(Base):

    __tablename__ = "stops"

    __table_args__ = (
        UniqueConstraint(
            "city",
            "stop_name",
            name="uq_stop_city_name",
        ),
        CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED', 'INACTIVE')",
            name="ck_stop_status",
        ),
        CheckConstraint(
            "length(trim(city)) > 0",
            name="ck_stop_city_not_empty",
        ),
        CheckConstraint(
            "length(trim(stop_name)) > 0",
            name="ck_stop_name_not_empty",
        ),
        CheckConstraint(
            "length(trim(address)) > 0",
            name="ck_stop_address_not_empty",
        ),
        CheckConstraint(
            "(latitude IS NULL AND longitude IS NULL) OR "
            "(latitude IS NOT NULL AND longitude IS NOT NULL)",
            name="ck_stop_coordinates_together",
        ),
        CheckConstraint(
            "latitude IS NULL OR latitude BETWEEN -90 AND 90",
            name="ck_stop_latitude_range",
        ),
        CheckConstraint(
            "longitude IS NULL OR longitude BETWEEN -180 AND 180",
            name="ck_stop_longitude_range",
        ),
        CheckConstraint(
            "(status IN ('APPROVED', 'REJECTED') AND reviewed_at IS NOT NULL) "
            "OR (status IN ('PENDING', 'INACTIVE') AND reviewed_at IS NULL)",
            name="ck_stop_review_timestamp",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    city: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    stop_name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
    )

    address: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    latitude: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 7),
        nullable=True,
    )

    longitude: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 7),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PENDING",
        server_default="PENDING",
    )

    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )