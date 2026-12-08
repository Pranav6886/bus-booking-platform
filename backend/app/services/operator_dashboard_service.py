from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.operator import Operator
from app.models.bus import Bus
from app.models.route import Route
from app.models.trip import Trip
from app.models.booking import Booking


def get_operator_dashboard(
    db: Session,
    operator_id: int,
) -> dict:
    """Return dashboard statistics for one operator."""

    operator = db.scalar(
        select(Operator).where(
            Operator.id == operator_id,
            Operator.status == "APPROVED",
        )
    )

    if operator is None:
        raise ValueError("Approved operator company not found")

    total_buses = db.scalar(
        select(func.count(Bus.id)).where(
            Bus.operator_id == operator_id
        )
    ) or 0

    active_buses = db.scalar(
        select(func.count(Bus.id)).where(
            Bus.operator_id == operator_id,
            Bus.status == "ACTIVE",
        )
    ) or 0

    total_routes = db.scalar(
        select(func.count(Route.id)).where(
            Route.operator_id == operator_id
        )
    ) or 0

    active_routes = db.scalar(
        select(func.count(Route.id)).where(
            Route.operator_id == operator_id,
            Route.status == "ACTIVE",
        )
    ) or 0

    total_trips = db.scalar(
        select(func.count(Trip.id)).where(
            Trip.operator_id == operator_id
        )
    ) or 0

    active_trips = db.scalar(
        select(func.count(Trip.id)).where(
            Trip.operator_id == operator_id,
            Trip.status == "ACTIVE",
        )
    ) or 0

    total_bookings = db.scalar(
        select(func.count(Booking.id))
        .join(Trip, Booking.trip_id == Trip.id)
        .where(Trip.operator_id == operator_id)
    ) or 0

    confirmed_bookings = db.scalar(
        select(func.count(Booking.id))
        .join(Trip, Booking.trip_id == Trip.id)
        .where(
            Trip.operator_id == operator_id,
            Booking.status == "CONFIRMED",
        )
    ) or 0

    return {
        "company": {
            "operator_id": operator.id,
            "company_name": operator.company_name,
            "legal_name": operator.legal_name,
            "registration_number": operator.registration_number,
            "status": operator.status,
        },
        "statistics": {
            "total_buses": total_buses,
            "active_buses": active_buses,
            "total_routes": total_routes,
            "active_routes": active_routes,
            "total_trips": total_trips,
            "active_trips": active_trips,
            "total_bookings": total_bookings,
            "confirmed_bookings": confirmed_bookings,
        },
    }
