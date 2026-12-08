
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class Route(Base):

    __tablename__ = "routes"

    __table_args__ = (
        CheckConstraint(
            "status IN ('DRAFT', 'ACTIVE', 'INACTIVE')",
            name="ck_route_status",
        ),
        CheckConstraint(
            "operator_id > 0",
            name="ck_route_operator_id_positive",
        ),
        CheckConstraint(
            "length(trim(route_name)) > 0",
            name="ck_route_name_not_empty",
        ),
        CheckConstraint(
            "length(trim(source_city)) > 0",
            name="ck_route_source_not_empty",
        ),
        CheckConstraint(
            "length(trim(destination_city)) > 0",
            name="ck_route_destination_not_empty",
        ),
        CheckConstraint(
            "lower(trim(source_city)) <> lower(trim(destination_city))",
            name="ck_route_different_cities",
        ),
        UniqueConstraint(
            "operator_id",
            "id",
            name="uq_route_operator_id",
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

    route_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    source_city: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    destination_city: Mapped[str] = mapped_column(
        String(100),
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
