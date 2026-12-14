
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.route import Route
from app.models.stop import Stop
from app.models.operator_stop import OperatorStop
from app.models.route_stop import RouteStop
from app.models.route_fare import RouteFare


def create_route(db: Session, operator_id: int, data) -> Route:
    route = Route(
        operator_id=operator_id,
        route_name=data.route_name,
        source_city=data.source_city,
        destination_city=data.destination_city,
        status="DRAFT",
    )
    db.add(route)
    db.commit()
    db.refresh(route)
    return route


def list_routes(db: Session, operator_id: int) -> list[Route]:
    return list(
        db.scalars(
            select(Route)
            .where(Route.operator_id == operator_id)
            .order_by(Route.created_at.desc())
        ).all()
    )


def get_route(db: Session, operator_id: int, route_id: int) -> Route:
    route = db.scalar(
        select(Route).where(
            Route.id == route_id,
            Route.operator_id == operator_id,
        )
    )
    if route is None:
        raise ValueError("Route not found")
    return route


def update_route(db: Session, route: Route, changes: dict) -> Route:
    for key, value in changes.items():
        if value is not None:
            setattr(route, key, value)

    if route.source_city.strip().lower() == route.destination_city.strip().lower():
        raise ValueError("Source and destination cities must differ")

    db.commit()
    db.refresh(route)
    return route


def update_route_status(db: Session, route: Route, new_status: str) -> Route:
    if new_status not in {"ACTIVE", "INACTIVE"}:
        raise ValueError("Invalid route status")

    if new_status == "ACTIVE":
        stops = list(
            db.scalars(
                select(RouteStop)
                .where(RouteStop.route_id == route.id)
                .order_by(RouteStop.stop_sequence)
            ).all()
        )
        if len(stops) < 2:
            raise ValueError("A route needs at least two stops before activation")

        first_stop = db.get(Stop, stops[0].stop_id)
        last_stop = db.get(Stop, stops[-1].stop_id)

        if (
            first_stop is None
            or last_stop is None
            or first_stop.city.lower() != route.source_city.lower()
            or last_stop.city.lower() != route.destination_city.lower()
        ):
            raise ValueError("First and last route stops must match route cities")

        configured_fares = set(db.execute(
            select(RouteFare.boarding_route_stop_id, RouteFare.dropping_route_stop_id)
            .where(RouteFare.route_id == route.id)
        ).all())
        missing_fares = [
            (board.id, drop.id)
            for board_index, board in enumerate(stops)
            for drop in stops[board_index + 1:]
            if board.is_boarding_allowed and drop.is_dropping_allowed
            and (board.id, drop.id) not in configured_fares
        ]
        if missing_fares:
            raise ValueError("Configure a fare for every allowed forward stop pair before activating the route")

    route.status = new_status
    db.commit()
    db.refresh(route)
    return route


def list_route_stops(db: Session, route_id: int) -> list[RouteStop]:
    return list(
        db.scalars(
            select(RouteStop)
            .where(RouteStop.route_id == route_id)
            .order_by(RouteStop.stop_sequence)
        ).all()
    )


def add_route_stop(
    db: Session,
    operator_id: int,
    route_id: int,
    data,
) -> RouteStop:
    route = db.scalar(
        select(Route).where(
            Route.id == route_id,
            Route.operator_id == operator_id,
        )
    )
    if route is None:
        raise ValueError("Route not found")

    if route.status != "DRAFT":
        raise ValueError("Only draft routes can be modified")

    association = db.scalar(
        select(OperatorStop).where(
            OperatorStop.operator_id == operator_id,
            OperatorStop.stop_id == data.stop_id,
            OperatorStop.approval_status == "APPROVED",
        )
    )
    if association is None:
        raise ValueError("Operator does not have approval for this stop")

    stop = db.scalar(
        select(Stop).where(
            Stop.id == data.stop_id,
            Stop.status == "APPROVED",
        )
    )
    if stop is None:
        raise ValueError("Stop is not approved")

    route_stop = RouteStop(
        operator_id=operator_id,
        route_id=route_id,
        stop_id=data.stop_id,
        stop_sequence=data.stop_sequence,
        is_boarding_allowed=data.is_boarding_allowed,
        is_dropping_allowed=data.is_dropping_allowed,
    )

    try:
        db.add(route_stop)
        db.commit()
        db.refresh(route_stop)
        return route_stop
    except IntegrityError:
        db.rollback()
        raise ValueError("Stop already exists or sequence is already occupied")


def update_route_stop(
    db: Session,
    operator_id: int,
    route_id: int,
    route_stop_id: int,
    changes: dict,
) -> RouteStop:
    route = get_route(db, operator_id, route_id)
    if route.status != "DRAFT":
        raise ValueError("Only draft routes can be modified")

    route_stop = db.scalar(
        select(RouteStop).where(
            RouteStop.id == route_stop_id,
            RouteStop.route_id == route_id,
            RouteStop.operator_id == operator_id,
        )
    )
    if route_stop is None:
        raise ValueError("Route stop not found")

    for key, value in changes.items():
        if value is not None:
            setattr(route_stop, key, value)

    try:
        db.commit()
        db.refresh(route_stop)
        return route_stop
    except IntegrityError:
        db.rollback()
        raise ValueError("Route stop sequence is already occupied")


def create_route_fare(
    db: Session,
    operator_id: int,
    route_id: int,
    data,
) -> RouteFare:
    route = get_route(db, operator_id, route_id)

    if route.status != "DRAFT":
        raise ValueError("Only draft routes can have their fares modified")

    boarding = db.scalar(
        select(RouteStop).where(
            RouteStop.id == data.boarding_route_stop_id,
            RouteStop.route_id == route_id,
            RouteStop.operator_id == operator_id,
        )
    )
    dropping = db.scalar(
        select(RouteStop).where(
            RouteStop.id == data.dropping_route_stop_id,
            RouteStop.route_id == route_id,
            RouteStop.operator_id == operator_id,
        )
    )

    if boarding is None or dropping is None:
        raise ValueError("Invalid boarding or dropping stop")

    if boarding.stop_sequence >= dropping.stop_sequence:
        raise ValueError("Boarding stop must come before dropping stop")

    if not boarding.is_boarding_allowed:
        raise ValueError("Boarding is not allowed at this stop")

    if not dropping.is_dropping_allowed:
        raise ValueError("Dropping is not allowed at this stop")

    fare = RouteFare(
        route_id=route_id,
        boarding_route_stop_id=boarding.id,
        dropping_route_stop_id=dropping.id,
        fare_amount=Decimal(data.fare_amount),
        currency="INR",
    )

    try:
        db.add(fare)
        db.commit()
        db.refresh(fare)
        return fare
    except IntegrityError:
        db.rollback()
        raise ValueError("This fare combination already exists")


def update_route_fare(db: Session, operator_id: int, route_id: int, fare_id: int, data) -> RouteFare:
    route = get_route(db, operator_id, route_id)
    if route.status != "DRAFT":
        raise ValueError("Only draft routes can have their fares modified")
    fare = db.scalar(select(RouteFare).where(RouteFare.id == fare_id, RouteFare.route_id == route_id))
    if fare is None:
        raise ValueError("Route fare not found")
    boarding = db.scalar(select(RouteStop).where(
        RouteStop.id == data.boarding_route_stop_id, RouteStop.route_id == route_id,
        RouteStop.operator_id == operator_id,
    ))
    dropping = db.scalar(select(RouteStop).where(
        RouteStop.id == data.dropping_route_stop_id, RouteStop.route_id == route_id,
        RouteStop.operator_id == operator_id,
    ))
    if boarding is None or dropping is None:
        raise ValueError("Invalid boarding or dropping stop")
    if boarding.stop_sequence >= dropping.stop_sequence:
        raise ValueError("Boarding stop must come before dropping stop")
    if not boarding.is_boarding_allowed or not dropping.is_dropping_allowed:
        raise ValueError("The selected stop pair is not allowed")
    duplicate = db.scalar(select(RouteFare.id).where(
        RouteFare.route_id == route_id,
        RouteFare.boarding_route_stop_id == boarding.id,
        RouteFare.dropping_route_stop_id == dropping.id,
        RouteFare.id != fare.id,
    ))
    if duplicate is not None:
        raise ValueError("This fare combination already exists")
    fare.boarding_route_stop_id = boarding.id
    fare.dropping_route_stop_id = dropping.id
    fare.fare_amount = Decimal(data.fare_amount)
    db.commit()
    db.refresh(fare)
    return fare


def list_route_fares(db: Session, operator_id: int, route_id: int):
    get_route(db, operator_id, route_id)

    return list(
        db.scalars(
            select(RouteFare)
            .where(RouteFare.route_id == route_id)
            .order_by(
                RouteFare.boarding_route_stop_id,
                RouteFare.dropping_route_stop_id,
            )
        ).all()
    )
