from math import ceil

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.bus import Bus
from app.models.bus_seat import BusSeat
from app.models.trip import Trip
from app.models.trip_seat_inventory import TripSeatInventory


def _create_bus_seats(db: Session, bus: Bus, total_seats: int, columns: int, decks: int):
    if bus.layout_type != "SLEEPER":
        decks = 1
    rows_per_deck = ceil(total_seats / (columns * decks))
    remaining = total_seats
    seats = []
    for floor in range(1, decks + 1):
        for row in range(1, rows_per_deck + 1):
            for column in range(1, columns + 1):
                if remaining <= 0:
                    break
                number = f"{floor}{row:02d}{column}"
                seats.append(BusSeat(
                    bus_id=bus.id,
                    seat_number=number,
                    seat_type="SLEEPER" if bus.layout_type == "SLEEPER" else "SEATER",
                    floor_number=floor,
                    row_number=row,
                    column_number=column,
                    is_window=column in (1, columns),
                    is_active=True,
                ))
                remaining -= 1
    db.add_all(seats)
    return seats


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
        db.flush()
        _create_bus_seats(db, bus, data.total_seats, data.seats_per_row, data.decks)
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
    if "total_seats" in changes or "layout_type" in changes:
        has_trips = db.scalar(select(Trip.id).where(Trip.bus_id == bus.id).limit(1)) is not None
        if has_trips:
            raise ValueError("Seat count or layout cannot change after a trip has been scheduled")
        existing = list(db.scalars(select(BusSeat).where(BusSeat.bus_id == bus.id).order_by(BusSeat.id)))
        columns = max((seat.column_number for seat in existing), default=4)
        decks = max((seat.floor_number for seat in existing), default=1)
        if bus.layout_type != "SLEEPER" and changes.get("layout_type", bus.layout_type) == "SLEEPER":
            decks = 1
        db.query(BusSeat).filter(BusSeat.bus_id == bus.id).delete(synchronize_session=False)
    for field, value in changes.items():
        setattr(bus, field, value)

    if "total_seats" in changes or "layout_type" in changes:
        db.flush()
        _create_bus_seats(db, bus, bus.total_seats, columns, decks)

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
