
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKeyConstraint,
    Integer,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class RouteStop(Base):

    __tablename__ = "route_stops"

    __table_args__ = (
        ForeignKeyConstraint(
            ["operator_id", "route_id"],
            ["routes.operator_id", "routes.id"],
            name="fk_route_stop_operator_route",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["operator_id", "stop_id"],
            ["operator_stops.operator_id", "operator_stops.stop_id"],
            name="fk_route_stop_operator_stop",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "route_id",
            "stop_id",
            name="uq_route_stop",
        ),
        UniqueConstraint(
            "route_id",
            "stop_sequence",
            name="uq_route_stop_sequence",
        ),
        UniqueConstraint(
            "route_id",
            "id",
            name="uq_route_stop_route_id_id",
        ),
        CheckConstraint(
            "operator_id > 0 AND route_id > 0 AND stop_id > 0",
            name="ck_route_stop_positive_ids",
        ),
        CheckConstraint(
            "stop_sequence > 0",
            name="ck_route_stop_sequence_positive",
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
        index=True,
    )

    route_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    stop_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
    )

    stop_sequence: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    is_boarding_allowed: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="1",
    )

    is_dropping_allowed: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="1",
    )
