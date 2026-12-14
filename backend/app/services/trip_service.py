from datetime import date, datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, aliased

from app.models import (
    Booking, BookingSegment, Bus, BusSeat, Operator, Payment, Route, RouteFare, SeatAllocation,
    SeatLock, Stop, Trip, TripSeatInventory, TripStop, RouteStop,
)
from app.core.config import settings
from app.models.operator_settings import OperatorSettings


def expire_pending_bookings(db: Session, now: datetime | None = None) -> int:
    """Release seat allocations for demo payments abandoned for five minutes."""
    now = now or datetime.utcnow()
    expiry = now - timedelta(minutes=5)
    pending = db.execute(
        select(Payment, Booking)
        .join(Booking, Booking.id == Payment.booking_id)
        .where(Payment.status == "CREATED", Booking.status == "PENDING", Payment.created_at <= expiry)
        .with_for_update()
    ).all()
    for payment, booking in pending:
        payment.status = "FAILED"
        payment.failure_reason = "Demo payment expired"
        payment.completed_at = now
        booking.status = "FAILED"
        segment_ids = select(BookingSegment.id).where(
            BookingSegment.booking_id == booking.id,
            BookingSegment.status == "PENDING",
        )
        db.query(BookingSegment).filter(BookingSegment.id.in_(segment_ids)).update(
            {"status": "CANCELLED"}, synchronize_session=False,
        )
        db.query(SeatAllocation).filter(
            SeatAllocation.booking_segment_id.in_(segment_ids),
            SeatAllocation.status == "ACTIVE",
        ).update({"status": "RELEASED", "released_at": now}, synchronize_session=False)
    if pending:
        db.commit()
    return len(pending)


def search_trips(db: Session, source_city: str, destination_city: str, travel_date: date, passenger_count: int = 1):
    expire_pending_bookings(db)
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
            Trip.departure_datetime > datetime.utcnow(),
            Route.status == "ACTIVE",
            Bus.status == "ACTIVE",
            Operator.status == "APPROVED",
            or_(board_stop.city.ilike(source_city.strip()), board_stop.stop_name.ilike(source_city.strip())),
            or_(drop_stop.city.ilike(destination_city.strip()), drop_stop.stop_name.ilike(destination_city.strip())),
            board_ts.stop_sequence < drop_ts.stop_sequence,
        )
        .order_by(Trip.departure_datetime)
    )
    rows = db.execute(stmt).all()
    results = []
    seen_trip_ids = set()
    for trip, route, bus, operator, board, drop, fare in rows:
        available_seats = sum(
            1 for seat in list_seats(db, trip.id, board.id, drop.id, expire=False)
            if seat["is_available"]
        )
        if available_seats < passenger_count:
            continue
        if trip.id in seen_trip_ids:
            continue
        seen_trip_ids.add(trip.id)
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
            "amenities": [amenity.amenity_name for amenity in bus.amenities if amenity.status == "ACTIVE"],
            "total_seats": bus.total_seats,
            "available_seats": available_seats,
            "departure_datetime": trip.departure_datetime.replace(tzinfo=timezone.utc),
            "arrival_datetime": trip.arrival_datetime.replace(tzinfo=timezone.utc),
            "fare_amount": fare.fare_amount,
            "currency": fare.currency,
        })
    return results


def _naive_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        value = value.replace(tzinfo=ZoneInfo(settings.APP_TIMEZONE))
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def _service_date(value: datetime):
    if value.tzinfo is None:
        return value.date()
    return value.astimezone(ZoneInfo(settings.APP_TIMEZONE)).date()


def list_operator_trips(db: Session, operator_id: int):
    rows = db.execute(
        select(Trip, Route.route_name, Bus.bus_name)
        .join(Route, Route.id == Trip.route_id)
        .join(Bus, Bus.id == Trip.bus_id)
        .where(Trip.operator_id == operator_id)
        .order_by(Trip.departure_datetime.desc())
    ).all()
    return [{
        "id": trip.id,
        "route_id": trip.route_id,
        "route_name": route_name,
        "bus_id": trip.bus_id,
        "bus_name": bus_name,
        "service_date": trip.service_date,
        "departure_datetime": trip.departure_datetime.replace(tzinfo=timezone.utc),
        "arrival_datetime": trip.arrival_datetime.replace(tzinfo=timezone.utc),
        "status": trip.status,
    } for trip, route_name, bus_name in rows]


def create_operator_trip(db: Session, operator_id: int, data):
    """Create a bookable schedule and materialize its stop and seat inventory."""
    from app.models import Bus, BusSeat, Route, RouteFare, RouteStop, TripSeatInventory

    departure = _naive_utc(data.departure_datetime)
    arrival = _naive_utc(data.arrival_datetime)
    now = datetime.utcnow()
    if departure <= now:
        raise HTTPException(400, "Departure must be in the future")
    if arrival <= departure:
        raise HTTPException(400, "Arrival must be after departure")

    route = db.scalar(select(Route).where(
        Route.id == data.route_id,
        Route.operator_id == operator_id,
        Route.status == "ACTIVE",
    ))
    if route is None:
        raise HTTPException(400, "Select an active route owned by your operator account")
    bus = db.scalar(select(Bus).where(
        Bus.id == data.bus_id,
        Bus.operator_id == operator_id,
        Bus.status == "ACTIVE",
    ))
    if bus is None:
        raise HTTPException(400, "Select an active bus owned by your operator account")

    route_stops = list(db.scalars(
        select(RouteStop)
        .where(RouteStop.route_id == route.id, RouteStop.operator_id == operator_id)
        .order_by(RouteStop.stop_sequence)
    ))
    if len(route_stops) < 2:
        raise HTTPException(400, "The active route must have at least two stops")

    fares = list(db.scalars(select(RouteFare).where(RouteFare.route_id == route.id)))
    configured_pairs = {(fare.boarding_route_stop_id, fare.dropping_route_stop_id) for fare in fares}
    missing_pairs = [
        (board.id, drop.id)
        for board_index, board in enumerate(route_stops)
        for drop in route_stops[board_index + 1:]
        if board.is_boarding_allowed and drop.is_dropping_allowed
        if (board.id, drop.id) not in configured_pairs
    ]
    if missing_pairs:
        raise HTTPException(400, "Configure a fare for every forward stop pair before scheduling this trip")

    bus_seats = list(db.scalars(select(BusSeat).where(
        BusSeat.bus_id == bus.id,
        BusSeat.is_active.is_(True),
    ).order_by(BusSeat.floor_number, BusSeat.row_number, BusSeat.column_number)))
    if len(bus_seats) != bus.total_seats:
        raise HTTPException(409, "The bus seating layout does not match its configured seat count")

    operator_settings = db.scalar(select(OperatorSettings).where(OperatorSettings.operator_id == operator_id))
    buffer_minutes = operator_settings.turnaround_buffer_minutes if operator_settings else 60
    buffer = timedelta(minutes=buffer_minutes)
    overlapping_trip = db.scalar(select(Trip.id).where(
        Trip.bus_id == bus.id,
        Trip.status.in_(["SCHEDULED", "ACTIVE"]),
        Trip.departure_datetime < arrival + buffer,
        Trip.arrival_datetime > departure - buffer,
    ).limit(1))
    if overlapping_trip is not None:
        raise HTTPException(409, "This bus already has a trip within the configured turnaround window")

    trip = Trip(
        operator_id=operator_id,
        route_id=route.id,
        bus_id=bus.id,
        service_date=_service_date(data.departure_datetime),
        departure_datetime=departure,
        arrival_datetime=arrival,
        status="SCHEDULED",
    )
    try:
        db.add(trip)
        db.flush()
        trip_stops = []
        for index, route_stop in enumerate(route_stops):
            trip_stops.append(TripStop(
                trip_id=trip.id,
                route_id=route.id,
                route_stop_id=route_stop.id,
                stop_sequence=route_stop.stop_sequence,
                departure_datetime=departure if index == 0 else None,
                arrival_datetime=arrival if index == len(route_stops) - 1 else None,
            ))
        db.add_all(trip_stops)
        db.add_all([
            TripSeatInventory(trip_id=trip.id, bus_id=bus.id, bus_seat_id=seat.id)
            for seat in bus_seats
        ])
        db.commit()
        db.refresh(trip)
        return trip
    except Exception:
        db.rollback()
        raise


def update_operator_trip_status(db: Session, operator_id: int, trip_id: int, new_status: str):
    trip = db.scalar(select(Trip).where(Trip.id == trip_id, Trip.operator_id == operator_id))
    if trip is None:
        raise HTTPException(404, "Trip not found")
    if trip.status in {"COMPLETED", "CANCELLED"}:
        raise HTTPException(409, f"A {trip.status.lower()} trip cannot be changed")
    if new_status == "ACTIVE" and trip.departure_datetime <= datetime.utcnow():
        raise HTTPException(400, "A trip can only be activated before it departs")
    trip.status = new_status
    db.commit()
    db.refresh(trip)
    return trip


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


def _availability_status(db: Session, trip_id: int, inventory_id: int, start_seq: int, end_seq: int, now: datetime):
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
            return "LOCKED"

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
            return "BOOKED"
    return "AVAILABLE"


def _overlaps(db: Session, trip_id: int, inventory_id: int, start_seq: int, end_seq: int, now: datetime):
    return _availability_status(db, trip_id, inventory_id, start_seq, end_seq, now) != "AVAILABLE"


def list_seats(db: Session, trip_id: int, boarding_id: int, dropping_id: int, expire: bool = True):
    if expire:
        expire_pending_bookings(db)
    trip = db.get(Trip, trip_id)
    if trip is None:
        raise HTTPException(404, "Trip not found")
    if trip.status not in {"SCHEDULED", "ACTIVE"} or trip.departure_datetime <= datetime.utcnow():
        raise HTTPException(409, "This trip is not available for seat selection")
    start_seq, end_seq = _segment_sequences(db, trip_id, boarding_id, dropping_id)
    rows = db.execute(
        select(TripSeatInventory, BusSeat)
        .join(BusSeat, BusSeat.id == TripSeatInventory.bus_seat_id)
        .where(TripSeatInventory.trip_id == trip_id, BusSeat.is_active.is_(True))
        .order_by(BusSeat.floor_number, BusSeat.row_number, BusSeat.column_number)
    ).all()
    now = datetime.utcnow()
    result = []
    for inventory, seat in rows:
        availability_status = _availability_status(db, trip_id, inventory.id, start_seq, end_seq, now)
        result.append({
            "inventory_id": inventory.id,
            "bus_seat_id": seat.id,
            "seat_number": seat.seat_number,
            "seat_type": seat.seat_type,
            "floor_number": seat.floor_number,
            "row_number": seat.row_number,
            "column_number": seat.column_number,
            "is_window": seat.is_window,
            "is_available": availability_status == "AVAILABLE",
            "availability_status": availability_status,
        })
    return result


def create_seat_lock(db: Session, data):
    expire_pending_bookings(db)
    trip = db.get(Trip, data.trip_id)
    if trip is None or trip.status not in ("SCHEDULED", "ACTIVE") or trip.departure_datetime <= datetime.utcnow():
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
