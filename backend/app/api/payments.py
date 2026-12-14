
from datetime import datetime
import hashlib
from uuid import uuid4
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.api.auth import get_optional_customer
from app.models.user import User
from app.models.payment import Payment
from app.models.booking import Booking
from app.models.booking_segment import BookingSegment
from app.models.seat_allocation import SeatAllocation

router = APIRouter(prefix="/payments", tags=["Payments"])


class MockPaymentRequest(BaseModel):
    outcome: Literal["SUCCESS", "FAILED"]
    guest_access_token: str | None = None


@router.post("/mock/{payment_id}")
def process_mock_payment(
    payment_id: int,
    data: MockPaymentRequest,
    db: Session = Depends(get_db),
    customer: User | None = Depends(get_optional_customer),
):
    try:
        payment = (
            db.query(Payment)
            .filter(Payment.id == payment_id)
            .with_for_update()
            .first()
        )

        if not payment:
            raise HTTPException(404, "Payment not found")

        booking = db.query(Booking).filter(Booking.id == payment.booking_id).with_for_update().first()

        if not booking:
            raise HTTPException(404, "Booking not found")

        if booking.customer_id is not None:
            if customer is None or booking.customer_id != customer.id:
                raise HTTPException(404, "Booking not found")
        else:
            token_hash = hashlib.sha256((data.guest_access_token or "").encode()).hexdigest()
            if not data.guest_access_token or booking.guest_access_token_hash != token_hash:
                raise HTTPException(404, "Booking not found")

        if payment.status != "CREATED" or booking.status != "PENDING":
            raise HTTPException(409, "Payment already processed")

        now = datetime.utcnow()
        mock_id = uuid4().hex[:16].upper()

        payment.razorpay_order_id = f"MOCK_ORDER_{mock_id}"
        payment.razorpay_payment_id = f"MOCK_PAY_{mock_id}"
        payment.completed_at = now

        if data.outcome == "SUCCESS":
            payment.status = "SUCCESS"
            booking.status = "CONFIRMED"

            db.query(BookingSegment).filter(
                BookingSegment.booking_id == booking.id
            ).update(
                {"status": "CONFIRMED"},
                synchronize_session=False,
            )

        else:
            payment.status = "FAILED"
            payment.failure_reason = "Simulated payment failure"
            booking.status = "FAILED"

            db.query(BookingSegment).filter(
                BookingSegment.booking_id == booking.id
            ).update(
                {"status": "CANCELLED"},
                synchronize_session=False,
            )

            db.query(SeatAllocation).filter(
                SeatAllocation.status == "ACTIVE",
                SeatAllocation.booking_segment_id.in_(
                    db.query(BookingSegment.id).filter(
                        BookingSegment.booking_id == booking.id
                    )
                ),
            ).update(
                {"status": "RELEASED", "released_at": now},
                synchronize_session=False,
            )

        db.commit()

        return {
            "message": "Mock payment processed",
            "payment_id": payment.id,
            "payment_status": payment.status,
            "booking_id": booking.id,
            "booking_reference": booking.booking_reference,
            "booking_status": booking.status,
            "mock_transaction": True,
        }

    except Exception:
        db.rollback()
        raise
