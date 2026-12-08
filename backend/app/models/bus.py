
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class Bus(Base):

    __tablename__ = "buses"

    __table_args__ = (
        CheckConstraint(
            "bus_type IN ('AC', 'NON_AC')",
            name="ck_bus_type",
        ),
        CheckConstraint(
            "layout_type IN ('SEATER', 'SLEEPER', 'SEMI_SLEEPER')",
            name="ck_bus_layout",
        ),
        CheckConstraint(
            "status IN ('DRAFT', 'ACTIVE', 'INACTIVE', 'SUSPENDED')",
            name="ck_bus_status",
        ),
        CheckConstraint(
            "total_seats > 0",
            name="ck_bus_total_seats_positive",
        ),
        CheckConstraint(
            "length(trim(bus_name)) > 0",
            name="ck_bus_name_not_empty",
        ),
        CheckConstraint(
            "length(trim(registration_number)) > 0",
            name="ck_bus_registration_not_empty",
        ),
        UniqueConstraint(
            "operator_id",
            "id",
            name="uq_bus_operator_id",
        ),
        Index(
            "ix_bus_operator_status",
            "operator_id",
            "status",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    operator_id: Mapped[int] = mapped_column(
        ForeignKey("operators.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    bus_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    registration_number: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        unique=True,
    )

    bus_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    layout_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    total_seats: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="DRAFT",
        server_default="DRAFT",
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

    amenities = relationship(
        "Amenity",
        secondary="bus_amenities",
        back_populates="buses",
    )
