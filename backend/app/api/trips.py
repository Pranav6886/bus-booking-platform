from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth import get_current_customer
from app.core.permissions import require_operator_permission
from app.db.session import get_db
from app.models.user import User
from app.models.trip import Trip
from app.models.trip_stop import TripStop
from app.models.route_stop import RouteStop
from app.models.stop import Stop

from app.schemas.trips import (
    SeatAvailabilityResponse,
    SeatLockRequest,
    SeatLockResponse,
    TripSearchResult,
    OperatorTripCreateRequest,
    OperatorTripStatusRequest,
)

from app.services.trip_service import (
    create_seat_lock,
    list_seats,
    release_seat_lock,
    search_trips,
    create_operator_trip,
    list_operator_trips,
    update_operator_trip_status,
)

router = APIRouter(tags=["Trip Search and Seat Availability"])


@router.get("/operator/trips")
def get_operator_trips(
    access: dict = Depends(require_operator_permission("TRIP_VIEW")),
    db: Session = Depends(get_db),
):
    return list_operator_trips(db, access["operator_id"])


@router.post("/operator/trips", status_code=status.HTTP_201_CREATED)
def schedule_operator_trip(
    data: OperatorTripCreateRequest,
    access: dict = Depends(require_operator_permission("TRIP_CREATE")),
    db: Session = Depends(get_db),
):
    return create_operator_trip(db, access["operator_id"], data)


@router.patch("/operator/trips/{trip_id}/status")
def change_operator_trip_status(
    trip_id: int,
    data: OperatorTripStatusRequest,
    access: dict = Depends(require_operator_permission("TRIP_STATUS_UPDATE")),
    db: Session = Depends(get_db),
):
    return update_operator_trip_status(db, access["operator_id"], trip_id, data.status)


@router.get("/trips/search", response_model=list[TripSearchResult])
def trip_search(
    source_city: str = Query(min_length=2, max_length=100),
    destination_city: str = Query(min_length=2, max_length=100),
    travel_date: date = Query(),
    db: Session = Depends(get_db),
):
    if source_city.strip().casefold() == destination_city.strip().casefold():
        raise HTTPException(
            status_code=400,
            detail="Source and destination must differ",
        )

    return search_trips(db, source_city, destination_city, travel_date)


@router.get("/trips/{trip_id}/stops")
def get_trip_stops(
    trip_id: int,
    db: Session = Depends(get_db),
):
    trip = db.get(Trip, trip_id)

    if trip is None:
        raise HTTPException(status_code=404, detail="Trip not found")

    stmt = (
        select(
            TripStop.id.label("trip_stop_id"),
            TripStop.stop_sequence,
            Stop.id.label("stop_id"),
            Stop.stop_name,
            Stop.city,
            Stop.address,
            RouteStop.is_boarding_allowed,
            RouteStop.is_dropping_allowed,
        )
        .join(
            RouteStop,
            RouteStop.id == TripStop.route_stop_id,
        )
        .join(
            Stop,
            Stop.id == RouteStop.stop_id,
        )
        .where(
            TripStop.trip_id == trip_id,
            TripStop.route_id == trip.route_id,
            Stop.status == "APPROVED",
        )
        .order_by(TripStop.stop_sequence)
    )

    rows = db.execute(stmt).mappings().all()

    return {
        "trip_id": trip_id,
        "stops": [dict(row) for row in rows],
    }


@router.get(
    "/trips/{trip_id}/seats",
    response_model=SeatAvailabilityResponse,
)
def trip_seats(
    trip_id: int,
    boarding_trip_stop_id: int = Query(gt=0),
    dropping_trip_stop_id: int = Query(gt=0),
    db: Session = Depends(get_db),
):
    seats = list_seats(
        db,
        trip_id,
        boarding_trip_stop_id,
        dropping_trip_stop_id,
    )

    return {
        "trip_id": trip_id,
        "boarding_trip_stop_id": boarding_trip_stop_id,
        "dropping_trip_stop_id": dropping_trip_stop_id,
        "seats": seats,
    }


@router.post(
    "/bookings/seat-locks",
    response_model=SeatLockResponse,
    status_code=status.HTTP_201_CREATED,
)
def lock_seat(
    data: SeatLockRequest,
    db: Session = Depends(get_db),
    current_customer: User = Depends(get_current_customer),
):
    lock = create_seat_lock(db, data)

    return {
        "lock_token": lock.lock_token,
        "trip_id": lock.trip_id,
        "bus_seat_id": data.bus_seat_id,
        "expires_at": lock.expires_at,
        "status": lock.status,
    }


@router.delete("/bookings/seat-locks/{lock_token}")
def unlock_seat(
    lock_token: str,
    db: Session = Depends(get_db),
    current_customer: User = Depends(get_current_customer),
):
    return release_seat_lock(db, lock_token)
