from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.bus import Bus


def create_bus(db: Session, operator_id: int, data):
    bus = Bus(
        operator_id=operator_id,
        bus_name=data.bus_name,
        registration_number=data.registration_number,
        bus_type=data.bus_type,
        layout_type=data.layout_type,
        total_seats=data.total_seats,
        status="DRAFT",
    )

    try:
        db.add(bus)
        db.commit()
        db.refresh(bus)
        return bus
    except IntegrityError:
        db.rollback()
        raise ValueError(
            "This bus registration number is already registered"
        )


def list_buses(db: Session, operator_id: int):
    return db.scalars(
        select(Bus)
        .where(Bus.operator_id == operator_id)
        .order_by(Bus.created_at.desc())
    ).all()


def get_bus(db: Session, operator_id: int, bus_id: int):
    return db.scalar(
        select(Bus).where(
            Bus.id == bus_id,
            Bus.operator_id == operator_id,
        )
    )


def update_bus(db: Session, bus: Bus, changes: dict):
    for field, value in changes.items():
        setattr(bus, field, value)

    try:
        db.commit()
        db.refresh(bus)
        return bus
    except IntegrityError:
        db.rollback()
        raise ValueError(
            "The bus registration number is already in use"
        )


def update_bus_status(db: Session, bus: Bus, new_status: str):
    bus.status = new_status
    db.commit()
    db.refresh(bus)
    return bus