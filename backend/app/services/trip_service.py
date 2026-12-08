from datetime import date, datetime, timedelta
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, aliased

from app.models import (
    BookingSegment, Bus, BusSeat, Operator, Route, RouteFare, SeatAllocation,
    SeatLock, Stop, Trip, TripSeatInventory, TripStop, RouteStop,
)


def search_trips(db: Session, source_city: str, destination_city: str, travel_date: date):
    board_ts = aliased(TripStop)
    drop_ts = aliased(TripStop)
    board_rs = aliased(RouteStop)
    drop_rs = aliased(RouteStop)
    board_stop = aliased(Stop)
    drop_stop = aliased(Stop)

    stmt = (
        select(Trip, Route, Bus, Operator, board_ts, drop_ts, RouteFare)
        .join(Route, Route.id == Trip.route_id)
        .join(Bus, Bus.id == Trip.bus_id)
        .join(Operator, Operator.id == Trip.operator_id)
        .join(board_ts, board_ts.trip_id == Trip.id)
        .join(drop_ts, drop_ts.trip_id == Trip.id)
        .join(board_rs, board_rs.id == board_ts.route_stop_id)
        .join(drop_rs, drop_rs.id == drop_ts.route_stop_id)
        .join(board_stop, board_stop.id == board_rs.stop_id)
        .join(drop_stop, drop_stop.id == drop_rs.stop_id)
        .join(RouteFare, and_(
            RouteFare.route_id == Route.id,
            RouteFare.boarding_route_stop_id == board_rs.id,
            RouteFare.dropping_route_stop_id == drop_rs.id,
        ))
        .where(
            Trip.service_date == travel_date,
            Trip.status.in_(["SCHEDULED", "ACTIVE"]),
            Route.status == "ACTIVE",
            Bus.status == "ACTIVE",
            board_stop.city.ilike(source_city.strip()),
            drop_stop.city.ilike(destination_city.strip()),
            board_ts.stop_sequence < drop_ts.stop_sequence,
        )
        .order_by(Trip.departure_datetime)
    )
    rows = db.execute(stmt).all()
    results = []
    for trip, route, bus, operator, board, drop, fare in rows:
        results.append({
            "trip_id": trip.id,
            "operator_id": operator.id,
            "operator_name": operator.company_name,
            "route_id": route.id,
            "route_name": route.route_name,
            "source_city": source_city,
            "destination_city": destination_city,
            "bus_id": bus.id,
            "bus_name": bus.bus_name,
            "bus_type": bus.bus_type,
            "layout_type": bus.layout_type,
            "total_seats": bus.total_seats,
            "departure_datetime": trip.departure_datetime,
            "arrival_datetime": trip.arrival_datetime,
            "fare_amount": fare.fare_amount,
            "currency": fare.currency,
        })
    return results


def _segment_sequences(db: Session, trip_id: int, boarding_id: int, dropping_id: int):
    stops = db.execute(
        select(TripStop.id, TripStop.stop_sequence)
        .where(TripStop.trip_id == trip_id, TripStop.id.in_([boarding_id, dropping_id]))
    ).all()
    seq = {row.id: row.stop_sequence for row in stops}
    if boarding_id not in seq or dropping_id not in seq:
        raise HTTPException(404, "Boarding or dropping stop does not belong to this trip")
    if seq[boarding_id] >= seq[dropping_id]:
        raise HTTPException(400, "Dropping stop must be after boarding stop")
    return seq[boarding_id], seq[dropping_id]


def _overlaps(db: Session, trip_id: int, inventory_id: int, start_seq: int, end_seq: int, now: datetime):
    # Held locks only block while unexpired; confirmed/pending active allocations block their segment.
    held = db.execute(
        select(SeatLock, TripStop.stop_sequence, TripStop.id)
        .join(TripStop, TripStop.id == SeatLock.boarding_trip_stop_id)
        .where(SeatLock.trip_id == trip_id, SeatLock.inventory_id == inventory_id,
               SeatLock.status == "HELD", SeatLock.expires_at > now)
    ).all()
    for lock, other_start, _ in held:
        drop_seq = db.scalar(select(TripStop.stop_sequence).where(TripStop.id == lock.dropping_trip_stop_id))
        if drop_seq is not None and start_seq < drop_seq and other_start < end_seq:
            return True

    allocations = db.execute(
        select(BookingSegment, TripStop.stop_sequence)
        .join(SeatAllocation, and_(SeatAllocation.booking_segment_id == BookingSegment.id,
                                  SeatAllocation.status == "ACTIVE"))
        .join(TripStop, TripStop.id == BookingSegment.boarding_trip_stop_id)
        .where(BookingSegment.trip_id == trip_id,
               BookingSegment.bus_seat_id == db.scalar(select(TripSeatInventory.bus_seat_id).where(TripSeatInventory.id == inventory_id)),
               BookingSegment.status.in_(["PENDING", "CONFIRMED"]))
    ).all()
    for segment, other_start in allocations:
        other_end = db.scalar(select(TripStop.stop_sequence).where(TripStop.id == segment.dropping_trip_stop_id))
        if other_end is not None and start_seq < other_end and other_start < end_seq:
            return True
    return False


def list_seats(db: Session, trip_id: int, boarding_id: int, dropping_id: int):
    trip = db.get(Trip, trip_id)
    if trip is None:
        raise HTTPException(404, "Trip not found")
    start_seq, end_seq = _segment_sequences(db, trip_id, boarding_id, dropping_id)
    rows = db.execute(
        select(TripSeatInventory, BusSeat)
        .join(BusSeat, BusSeat.id == TripSeatInventory.bus_seat_id)
        .where(TripSeatInventory.trip_id == trip_id, BusSeat.is_active.is_(True))
        .order_by(BusSeat.floor_number, BusSeat.row_number, BusSeat.column_number)
    ).all()
    now = datetime.utcnow()
    return [{
        "inventory_id": inventory.id,
        "bus_seat_id": seat.id,
        "seat_number": seat.seat_number,
        "seat_type": seat.seat_type,
        "floor_number": seat.floor_number,
        "row_number": seat.row_number,
        "column_number": seat.column_number,
        "is_window": seat.is_window,
        "is_available": not _overlaps(db, trip_id, inventory.id, start_seq, end_seq, now),
    } for inventory, seat in rows]


def create_seat_lock(db: Session, data):
    trip = db.get(Trip, data.trip_id)
    if trip is None or trip.status not in ("SCHEDULED", "ACTIVE"):
        raise HTTPException(404, "Available trip not found")
    start_seq, end_seq = _segment_sequences(db, data.trip_id, data.boarding_trip_stop_id, data.dropping_trip_stop_id)

    inventory = db.execute(
        select(TripSeatInventory).where(
            TripSeatInventory.trip_id == data.trip_id,
            TripSeatInventory.bus_seat_id == data.bus_seat_id,
        ).with_for_update()
    ).scalar_one_or_none()
    if inventory is None:
        raise HTTPException(404, "Seat is not part of this trip")
    seat = db.get(BusSeat, data.bus_seat_id)
    if seat is None or not seat.is_active:
        raise HTTPException(409, "Seat is inactive")

    now = datetime.utcnow()
    db.query(SeatLock).filter(
        SeatLock.trip_id == data.trip_id,
        SeatLock.status == "HELD",
        SeatLock.expires_at <= now,
    ).update({SeatLock.status: "EXPIRED"}, synchronize_session=False)

    if _overlaps(db, data.trip_id, inventory.id, start_seq, end_seq, now):
        raise HTTPException(409, "Seat is already held or booked for an overlapping journey segment")

    lock = SeatLock(
    inventory_id=inventory.id,
    trip_id=data.trip_id,
    boarding_trip_stop_id=data.boarding_trip_stop_id,
    dropping_trip_stop_id=data.dropping_trip_stop_id,
    lock_token=uuid4().hex,
    created_at=now,
    expires_at=now + timedelta(minutes=5),
    status="HELD",
)
    db.add(lock)
    db.commit()
    db.refresh(lock)
    return lock


def release_seat_lock(db: Session, lock_token: str):
    lock = db.execute(select(SeatLock).where(SeatLock.lock_token == lock_token).with_for_update()).scalar_one_or_none()
    if lock is None:
        raise HTTPException(404, "Seat lock not found")
    if lock.status != "HELD":
        raise HTTPException(409, f"Seat lock is already {lock.status.lower()}")
    lock.status = "RELEASED"
    db.commit()
    return {"message": "Seat lock released"}
