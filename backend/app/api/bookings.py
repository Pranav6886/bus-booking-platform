
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.auth import get_current_customer
from app.db.session import get_db
from app.models.user import User
from app.models.booking import Booking
from app.models.booking_passenger import BookingPassenger
from app.models.booking_segment import BookingSegment
from app.models.payment import Payment
from app.schemas.bookings import (
    BookingCreateRequest,
    BookingCreateResponse,
)
from app.services.booking_service import create_booking
from fastapi.responses import StreamingResponse
from app.services.ticket_service import generate_ticket_pdf

router = APIRouter(prefix="/bookings", tags=["Bookings"])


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