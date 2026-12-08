from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.auth import get_current_customer
from app.db.session import get_db
from app.models.user import User
from app.schemas.cancellations import CancellationRequest
from app.services.cancellation_service import cancel_booking_segment

router = APIRouter(prefix="/cancellations", tags=["Cancellations"])


@router.post("/bookings/{booking_id}/segments/{segment_id}")
def request_booking_cancellation(
    booking_id: int,
    segment_id: int,
    data: CancellationRequest,
    db: Session = Depends(get_db),
    current_customer: User = Depends(get_current_customer),
):
    return cancel_booking_segment(
        db=db,
        booking_id=booking_id,
        segment_id=segment_id,
        customer_id=current_customer.id,
        reason=data.reason,
    )
