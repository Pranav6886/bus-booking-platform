
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.auth import get_current_customer
from app.db.session import get_db
from app.models.user import User
from app.models.booking import Booking
from app.models.booking_passenger import BookingPassenger
from app.models.booking_segment import BookingSegment
from app.models.bus import Bus
from app.models.bus_seat import BusSeat
from app.models.payment import Payment
from app.models.operator import Operator
from app.models.route import Route
from app.models.route_stop import RouteStop
from app.models.stop import Stop
from app.models.trip import Trip
from app.models.trip_stop import TripStop
from app.schemas.bookings import (
    BookingCreateRequest,
    BookingCreateResponse,
)
from app.services.booking_service import create_booking
from fastapi.responses import StreamingResponse
from app.services.ticket_service import generate_ticket_pdf

router = APIRouter(prefix="/bookings", tags=["Bookings"])


@router.get("/mine")
def list_my_bookings(
    db: Session = Depends(get_db),
    current_customer: User = Depends(get_current_customer),
):
    """Return the authenticated customer's journeys and ticket details."""
    bookings = (
        db.query(Booking)
        .filter(Booking.customer_id == current_customer.id)
        .order_by(Booking.created_at.desc())
        .all()
    )
    results = []
    for booking in bookings:
        trip = db.get(Trip, booking.trip_id)
        route = db.get(Route, trip.route_id) if trip else None
        bus = db.get(Bus, trip.bus_id) if trip else None
        operator = db.get(Operator, trip.operator_id) if trip else None
        segments = db.query(BookingSegment).filter(
            BookingSegment.booking_id == booking.id
        ).all()
        segment_rows = []
        for segment in segments:
            passenger = db.get(BookingPassenger, segment.passenger_id)
            seat = db.get(BusSeat, segment.bus_seat_id)
            board_trip_stop = db.get(TripStop, segment.boarding_trip_stop_id)
            drop_trip_stop = db.get(TripStop, segment.dropping_trip_stop_id)
            board_route_stop = db.get(RouteStop, board_trip_stop.route_stop_id) if board_trip_stop else None
            drop_route_stop = db.get(RouteStop, drop_trip_stop.route_stop_id) if drop_trip_stop else None
            board_stop = db.get(Stop, board_route_stop.stop_id) if board_route_stop else None
            drop_stop = db.get(Stop, drop_route_stop.stop_id) if drop_route_stop else None
            segment_rows.append({
                "id": segment.id,
                "passenger_name": passenger.passenger_name if passenger else "Passenger",
                "seat_number": seat.seat_number if seat else "—",
                "boarding_city": board_stop.city if board_stop else None,
                "dropping_city": drop_stop.city if drop_stop else None,
                "status": segment.status,
                "fare_amount": segment.fare_amount,
            })
        results.append({
            "id": booking.id,
            "booking_reference": booking.booking_reference,
            "status": booking.status,
            "total_fare": booking.total_fare,
            "currency": booking.currency,
            "created_at": booking.created_at,
            "departure_datetime": trip.departure_datetime if trip else None,
            "arrival_datetime": trip.arrival_datetime if trip else None,
            "source_city": route.source_city if route else "—",
            "destination_city": route.destination_city if route else "—",
            "operator_name": operator.company_name if operator else "—",
            "bus_name": bus.bus_name if bus else "—",
            "segments": segment_rows,
        })
    return results


@router.post(
    "",
    response_model=BookingCreateResponse,
    status_code=201,
)
def create_customer_booking(
    data: BookingCreateRequest,
    db: Session = Depends(get_db),
    current_customer: User = Depends(get_current_customer),
):
    return create_booking(
        db=db,
        data=data,
        customer_id=current_customer.id,
    )


@router.get("/{booking_id}")
def get_booking_details(
    booking_id: int,
    db: Session = Depends(get_db),
    current_customer: User = Depends(get_current_customer),
):
    booking = (
        db.query(Booking)
        .filter(
            Booking.id == booking_id,
            Booking.customer_id == current_customer.id,
        )
        .first()
    )

    if not booking:
        raise HTTPException(
            status_code=404,
            detail="Booking not found",
        )

    passengers = (
        db.query(BookingPassenger)
        .filter(BookingPassenger.booking_id == booking.id)
        .all()
    )

    segments = (
        db.query(BookingSegment)
        .filter(BookingSegment.booking_id == booking.id)
        .all()
    )

    payment = (
        db.query(Payment)
        .filter(Payment.booking_id == booking.id)
        .order_by(Payment.id.desc())
        .first()
    )

    return {
        "booking_id": booking.id,
        "booking_reference": booking.booking_reference,
        "trip_id": booking.trip_id,
        "booking_status": booking.status,
        "total_fare": booking.total_fare,
        "currency": booking.currency,
        "passengers": [
            {
                "passenger_id": passenger.id,
                "name": passenger.passenger_name,
                "age": passenger.passenger_age,
                "gender": passenger.passenger_gender,
                "fare": passenger.fare_amount,
            }
            for passenger in passengers
        ],
        "journey_segments": [
            {
                "passenger_id": segment.passenger_id,
                "bus_seat_id": segment.bus_seat_id,
                "boarding_stop_id": segment.boarding_trip_stop_id,
                "dropping_stop_id": segment.dropping_trip_stop_id,
                "fare": segment.fare_amount,
                "status": segment.status,
            }
            for segment in segments
        ],
        "payment": (
            {
                "payment_id": payment.id,
                "amount": payment.amount,
                "status": payment.status,
                "currency": payment.currency,
                "completed_at": payment.completed_at,
            }
            if payment else None
        ),
    }

@router.get("/{booking_id}/ticket")
def download_booking_ticket(
    booking_id: int,
    db: Session = Depends(get_db),
    current_customer: User = Depends(get_current_customer),
):
    booking = (
        db.query(Booking)
        .filter(
            Booking.id == booking_id,
            Booking.customer_id == current_customer.id,
        )
        .first()
    )

    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    try:
        pdf_buffer = generate_ticket_pdf(db, booking_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return StreamingResponse(
        pdf_buffer,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'attachment; filename="ticket_{booking.booking_reference}.pdf"'
            )
        },
    )
