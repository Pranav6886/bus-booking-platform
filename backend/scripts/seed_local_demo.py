"""Seed a comparable, bookable Mumbai–Pune demo service for local testing.

Creates the same Mumbai–Lonavala–Pune route for every approved operator and
schedules its active buses for the next two weeks. Fares vary slightly by
operator. The script only adds missing demo data and is safe to rerun.

From backend/: PYTHONPATH=. .venv/bin/python scripts/seed_local_demo.py --dry-run
              PYTHONPATH=. .venv/bin/python scripts/seed_local_demo.py --apply
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.core.config import settings
from app.db.session import SessionLocal, engine
from app.models import (
    Bus,
    BusSeat,
    Operator,
    OperatorStop,
    Route,
    RouteFare,
    RouteStop,
    Stop,
    Trip,
    TripSeatInventory,
    TripStop,
)

CORRIDOR = ("Mumbai", "Lonavala", "Pune")
DEMO_ROUTE_SUFFIX = "Mumbai - Pune Demo Service"


def get_or_create_stop(db, city: str) -> Stop:
    name = f"{city} Central Bus Stand"
    stop = db.scalar(select(Stop).where(Stop.city == city, Stop.stop_name == name))
    if stop is None:
        stop = Stop(city=city, stop_name=name, address=f"{name}, India",
                    status="APPROVED", reviewed_at=datetime.utcnow())
        db.add(stop)
        db.flush()
    return stop


def ensure_operator_stop(db, operator_id: int, stop_id: int) -> None:
    link = db.scalar(select(OperatorStop).where(
        OperatorStop.operator_id == operator_id, OperatorStop.stop_id == stop_id))
    if link is None:
        db.add(OperatorStop(operator_id=operator_id, stop_id=stop_id,
                            approval_status="APPROVED", approved_at=datetime.utcnow()))
    elif link.approval_status != "APPROVED":
        link.approval_status = "APPROVED"
        link.approved_at = datetime.utcnow()


def ensure_route(db, operator: Operator, city_stops: list[Stop], price_index: int):
    route_name = f"{operator.company_name} | {DEMO_ROUTE_SUFFIX}"
    route = db.scalar(select(Route).where(
        Route.operator_id == operator.id, Route.route_name == route_name))
    if route is None:
        route = Route(operator_id=operator.id, route_name=route_name,
                      source_city="Mumbai", destination_city="Pune", status="ACTIVE")
        db.add(route)
        db.flush()
    elif route.status != "ACTIVE":
        route.status = "ACTIVE"

    route_stops = []
    for sequence, stop in enumerate(city_stops, start=1):
        ensure_operator_stop(db, operator.id, stop.id)
        route_stop = db.scalar(select(RouteStop).where(
            RouteStop.route_id == route.id, RouteStop.stop_id == stop.id))
        if route_stop is None:
            route_stop = RouteStop(operator_id=operator.id, route_id=route.id,
                                   stop_id=stop.id, stop_sequence=sequence,
                                   is_boarding_allowed=True, is_dropping_allowed=True)
            db.add(route_stop)
            db.flush()
        route_stops.append(route_stop)

    # Each operator gets a modestly different direct fare, with consistent
    # fares for the two legs through Lonavala.
    fare_amounts = (
        Decimal(600 + 25 * price_index),
        Decimal(350 + 12 * price_index),
        Decimal(300 + 13 * price_index),
    )
    for (board, drop), amount in zip(
        ((route_stops[0], route_stops[2]),
         (route_stops[0], route_stops[1]),
         (route_stops[1], route_stops[2])),
        fare_amounts,
    ):
        fare = db.scalar(select(RouteFare).where(
            RouteFare.route_id == route.id,
            RouteFare.boarding_route_stop_id == board.id,
            RouteFare.dropping_route_stop_id == drop.id,
        ))
        if fare is None:
            db.add(RouteFare(route_id=route.id,
                             boarding_route_stop_id=board.id,
                             dropping_route_stop_id=drop.id,
                             fare_amount=amount, currency="INR"))
    db.flush()
    return route, route_stops


def ensure_bus_seats(db, bus: Bus) -> list[BusSeat]:
    seats = list(db.scalars(select(BusSeat).where(
        BusSeat.bus_id == bus.id, BusSeat.is_active.is_(True)
    ).order_by(BusSeat.floor_number, BusSeat.row_number, BusSeat.column_number)))
    if len(seats) < bus.total_seats:
        new_rows = []
        columns = 2 if bus.layout_type == "SLEEPER" else 4
        seat_type = "SLEEPER" if bus.layout_type == "SLEEPER" else "SEATER"
        start_row = max((seat.row_number for seat in seats), default=0) + 1
        for offset in range(bus.total_seats - len(seats)):
            row, col = divmod(offset, columns)
            new_rows.append(BusSeat(
                bus_id=bus.id,
                seat_number=f"{start_row + row}{chr(65 + col)}",
                seat_type=seat_type,
                floor_number=1,
                row_number=start_row + row,
                column_number=col + 1,
                is_window=col in (0, columns - 1),
                is_active=True,
            ))
        db.add_all(new_rows)
        db.flush()
        seats = list(db.scalars(select(BusSeat).where(
            BusSeat.bus_id == bus.id, BusSeat.is_active.is_(True)
        ).order_by(BusSeat.floor_number, BusSeat.row_number, BusSeat.column_number)))
    if bus.layout_type == "SLEEPER" and len(seats) == bus.total_seats:
        # Put half the berths on each deck and arrange them six across like the
        # reference layout. Use temporary unique positions to avoid collisions
        # with the old one-floor seat coordinates during updates.
        lower_count = (len(seats) + 1) // 2
        for index, seat in enumerate(seats):
            seat.seat_number = f"TMP{seat.id}"
            seat.floor_number = 99
            seat.row_number = 1000 + index
            seat.column_number = 1
        db.flush()
        for index, seat in enumerate(seats):
            on_lower = index < lower_count
            deck_index = index if on_lower else index - lower_count
            seat.floor_number = 1 if on_lower else 2
            seat.row_number = deck_index // 6 + 1
            seat.column_number = deck_index % 6 + 1
            seat.seat_number = f"{deck_index + 1}{'L' if on_lower else 'U'}"
            seat.seat_type = "SLEEPER"
        db.flush()
    # Keep inventory aligned with configured capacity if old demo data contains
    # extra inactive/legacy seat rows.
    return seats[:bus.total_seats]


def next_departure(db, bus_id: int, service_day: date, tz: ZoneInfo,
                   now_local: datetime) -> datetime | None:
    departure_local = datetime.combine(
        service_day,
        time(18, 0) if service_day == now_local.date() else time(17, 0),
        tzinfo=tz,
    )
    existing = list(db.scalars(select(Trip).where(
        Trip.bus_id == bus_id,
        Trip.service_date == service_day,
        Trip.status.in_(["SCHEDULED", "ACTIVE"]),
    )))
    turnaround = timedelta(hours=1)
    for trip in existing:
        arrival = trip.arrival_datetime.replace(tzinfo=timezone.utc).astimezone(tz)
        departure_local = max(departure_local, arrival + turnaround)
    if service_day == now_local.date():
        departure_local = max(departure_local, now_local + timedelta(hours=2))
    if departure_local.date() != service_day:
        return None
    return departure_local.astimezone(timezone.utc).replace(tzinfo=None)


def main() -> None:
    # This setup script emits a compact progress summary instead of logging
    # every SQL statement from the local development engine.
    engine.echo = False
    parser = argparse.ArgumentParser(description="Seed a shared operator-comparison route")
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.days <= 60:
        parser.error("--days must be between 1 and 60")
    if args.dry_run == args.apply:
        parser.error("Choose exactly one: --dry-run or --apply")

    db = SessionLocal()
    try:
        operators = list(db.scalars(select(Operator).where(
            Operator.status == "APPROVED").order_by(Operator.company_name)))
        active_buses = list(db.scalars(select(Bus).where(
            Bus.status == "ACTIVE").order_by(Bus.operator_id, Bus.id)))
        if args.dry_run:
            print("Dry run only; database will not be changed.")
            print(f"Approved operators: {len(operators)}")
            print(f"Active buses: {len(active_buses)}")
            print(f"Service dates: {args.days} days starting today")
            print("Planned route: Mumbai → Lonavala → Pune")
            print("Each operator receives a slightly different INR fare.")
            return

        tz = ZoneInfo(settings.APP_TIMEZONE)
        now_local = datetime.now(tz)
        city_stops = [get_or_create_stop(db, city) for city in CORRIDOR]
        operator_routes = {}
        for index, operator in enumerate(operators):
            operator_routes[operator.id] = ensure_route(db, operator, city_stops, index)
        db.flush()

        buses_by_operator: dict[int, list[tuple[Bus, list[BusSeat]]]] = {}
        for bus in active_buses:
            seats = ensure_bus_seats(db, bus)
            if len(seats) == bus.total_seats:
                buses_by_operator.setdefault(bus.operator_id, []).append((bus, seats))
        db.flush()

        created = 0
        for offset in range(args.days):
            service_day = now_local.date() + timedelta(days=offset)
            for operator in operators:
                route, route_stops = operator_routes[operator.id]
                for bus, seats in buses_by_operator.get(operator.id, []):
                    existing_trip = db.scalar(select(Trip.id).where(
                        Trip.route_id == route.id,
                        Trip.bus_id == bus.id,
                        Trip.service_date == service_day,
                        Trip.status.in_(["SCHEDULED", "ACTIVE"]),
                    ))
                    if existing_trip is not None:
                        continue
                    departure = next_departure(db, bus.id, service_day, tz, now_local)
                    if departure is None:
                        continue
                    arrival = departure + timedelta(hours=4)
                    trip = Trip(
                        operator_id=operator.id,
                        route_id=route.id,
                        bus_id=bus.id,
                        service_date=service_day,
                        departure_datetime=departure,
                        arrival_datetime=arrival,
                        status="SCHEDULED",
                    )
                    db.add(trip)
                    db.flush()
                    db.add_all([
                        TripStop(
                            trip_id=trip.id,
                            route_id=route.id,
                            route_stop_id=route_stop.id,
                            stop_sequence=index,
                            arrival_datetime=None if index == 1 else departure + timedelta(hours=2 * (index - 1)),
                            departure_datetime=departure if index == 1 else (
                                departure + timedelta(hours=2 * (index - 1), minutes=10)
                                if index < len(route_stops) else None
                            ),
                        )
                        for index, route_stop in enumerate(route_stops, start=1)
                    ])
                    db.add_all([
                        TripSeatInventory(trip_id=trip.id, bus_id=bus.id,
                                          bus_seat_id=seat.id)
                        for seat in seats
                    ])
                    created += 1
            db.flush()
        db.commit()
        ready_bus_count = sum(len(rows) for rows in buses_by_operator.values())
        print(f"Shared route ready for {len(operators)} operators and {ready_bus_count} active buses.")
        print(f"Added {created} upcoming trips with stops and seat inventory.")
        print("Search Mumbai to Pune to compare operator fares and bus options.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
