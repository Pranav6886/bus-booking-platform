
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class BusSeat(Base):
    __tablename__ = "bus_seats"

    __table_args__ = (
        UniqueConstraint(
            "bus_id",
            "id",
            name="uq_bus_seat_bus_id_id",
        ),
        UniqueConstraint(
            "bus_id",
            "seat_number",
            name="uq_bus_seat_number",
        ),
        UniqueConstraint(
            "bus_id",
            "floor_number",
            "row_number",
            "column_number",
            name="uq_bus_seat_physical_position",
        ),
        
        CheckConstraint(
            "bus_id > 0",
            name="ck_bus_seat_bus_id_positive",
        ),
        CheckConstraint(
            "seat_type IN ('SEATER', 'SLEEPER')",
            name="ck_bus_seat_type",
        ),
        CheckConstraint(
            "floor_number >= 1",
            name="ck_bus_seat_floor_positive",
        ),
        CheckConstraint(
            "`row_number` >= 1 AND column_number >= 1",
            name="ck_bus_seat_position_positive",
        ),
        CheckConstraint(
            "length(trim(seat_number)) > 0",
            name="ck_bus_seat_number_not_empty",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    bus_id: Mapped[int] = mapped_column(
        ForeignKey("buses.id", ondelete="CASCADE"),
        nullable=False,
    )

    seat_number: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
    )

    seat_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    floor_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default="1",
    )

    row_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    column_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    is_window: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="0",
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="1",
    )

    bus = relationship("Bus")
