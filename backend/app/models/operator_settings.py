
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class OperatorSettings(Base):

    __tablename__ = "operator_settings"

    __table_args__ = (
        UniqueConstraint(
            "operator_id",
            name="uq_operator_settings_operator",
        ),
    
        CheckConstraint(
            "turnaround_buffer_minutes >= 0",
            name="ck_operator_turnaround_buffer",
        ),
        CheckConstraint(
            "operator_id > 0",
            name="ck_operator_settings_operator_id_positive",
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
    )

    turnaround_buffer_minutes: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=60,
        server_default="60",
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
