from datetime import datetime
import hashlib
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException

from app.models.booking import Booking
from app.models.booking_segment import BookingSegment
from app.models.booking_cancellation import BookingCancellation
from app.models.booking_cancellation_snapshot import BookingCancellationSnapshot
from app.models.operator_cancellation_policy import OperatorCancellationPolicy
from app.models.cancellation_policy_slab import CancellationPolicySlab
from app.models.payment import Payment
from app.models.refund import Refund
from app.models.seat_allocation import SeatAllocation
from app.models.trip import Trip


def cancel_booking_segment(db, booking_id, segment_id, customer_id=None, reason=None, guest_access_token=None):
    try:
        # 1. Find the customer's booking
        booking_query = db.query(Booking).filter(Booking.id == booking_id)
        if customer_id is not None:
            booking_query = booking_query.filter(Booking.customer_id == customer_id)
        elif guest_access_token:
            booking_query = booking_query.filter(
                Booking.customer_id.is_(None),
                Booking.guest_access_token_hash == hashlib.sha256(guest_access_token.encode()).hexdigest(),
            )
        else:
            raise HTTPException(401, "Sign in or provide your guest booking access token")
        booking = booking_query.with_for_update().first()

        if not booking:
            raise HTTPException(404, "Booking not found")

        if booking.status != "CONFIRMED":
            raise HTTPException(
                400,
                "Only confirmed bookings can be cancelled",
            )

        # 2. Find the requested booking segment
        segment = (
            db.query(BookingSegment)
            .filter(
                BookingSegment.id == segment_id,
                BookingSegment.booking_id == booking_id,
            )
            .with_for_update()
            .first()
        )

        if not segment:
            raise HTTPException(404, "Booking segment not found")

        if segment.status != "CONFIRMED":
            raise HTTPException(409, "Segment is not cancellable")

        # 3. Find successful payment
        payment = (
            db.query(Payment)
            .filter(
                Payment.booking_id == booking_id,
                Payment.status.in_(["SUCCESS", "PARTIALLY_REFUNDED"]),
            )
            .order_by(Payment.id.desc())
            .first()
        )

        if not payment:
            raise HTTPException(400, "Successful payment not found")

        # 4. Check trip departure
        trip = db.query(Trip).filter(Trip.id == segment.trip_id).first()

        if not trip or trip.departure_datetime <= datetime.utcnow():
            raise HTTPException(400, "Journey departure has passed")

        hours_left = (
            trip.departure_datetime - datetime.utcnow()
        ).total_seconds() / 3600

        # 5. Find active operator cancellation policy
        policy = (
            db.query(OperatorCancellationPolicy)
            .filter(
                OperatorCancellationPolicy.operator_id == trip.operator_id,
                OperatorCancellationPolicy.status == "ACTIVE",
            )
            .first()
        )

        if not policy:
            raise HTTPException(
                400,
                "No active cancellation policy configured",
            )

        slabs = (
            db.query(CancellationPolicySlab)
            .filter(CancellationPolicySlab.policy_id == policy.id)
            .all()
        )

        # 6. Select cancellation slab
        # More than 24 hours: 100% refund
        # 2 hours to exactly 24 hours: 75% refund
        # Less than 2 hours: 50% refund

        if hours_left > 24:
            slab = next(
                (
                    item for item in slabs
                    if item.min_hours_before_departure == 24
                    and item.max_hours_before_departure is None
                ),
                None,
            )

        elif hours_left >= 2:
            slab = next(
                (
                    item for item in slabs
                    if item.min_hours_before_departure == 2
                    and item.max_hours_before_departure == 24
                ),
                None,
            )

        else:
            slab = next(
                (
                    item for item in slabs
                    if item.min_hours_before_departure == 0
                    and item.max_hours_before_departure == 2
                ),
                None,
            )

        if not slab:
            raise HTTPException(
                400,
                "No cancellation slab matches departure time",
            )

        # 7. Calculate cancellation charge and refund
        original_fare = Decimal(str(segment.fare_amount))

        charge = (
            original_fare * Decimal(str(slab.charge_percentage))
            / Decimal("100")
            + Decimal(str(slab.fixed_charge))
        ).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )

        charge = min(charge, original_fare)
        refund_amount = original_fare - charge

        # 8. Create cancellation record
        cancellation = BookingCancellation(
            booking_segment_id=segment.id,
            initiated_by=customer_id,
            original_fare=original_fare,
            cancellation_charge=charge,
            estimated_refund=refund_amount,
            currency="INR",
            reason=reason,
            status="REQUESTED",
        )

        db.add(cancellation)

        # 9. Save cancellation policy snapshot
        snapshot = BookingCancellationSnapshot(
            booking_segment_id=segment.id,
            policy_name=policy.policy_name,
            min_hours_before_departure=slab.min_hours_before_departure,
            max_hours_before_departure=slab.max_hours_before_departure,
            charge_percentage=slab.charge_percentage,
            fixed_charge=slab.fixed_charge,
            currency="INR",
        )

        db.add(snapshot)

        # 10. Cancel booking segment
        segment.status = "CANCELLED"

        # 11. Release allocated seat
        allocation = (
            db.query(SeatAllocation)
            .filter(
                SeatAllocation.booking_segment_id == segment.id,
                SeatAllocation.status == "ACTIVE",
            )
            .with_for_update()
            .first()
        )

        if allocation:
            allocation.status = "CANCELLED"
            allocation.released_at = datetime.utcnow()

        # 12. Create simulated refund record
        if refund_amount > 0:
            db.add(
                Refund(
                    payment_id=payment.id,
                    amount=refund_amount,
                    currency="INR",
                    status="PENDING",
                    reason=(
                        f"Cancellation for booking "
                        f"{booking.booking_reference}"
                    ),
                )
            )

        # 13. Update booking status if all segments are cancelled
        remaining = (
            db.query(BookingSegment)
            .filter(
                BookingSegment.booking_id == booking_id,
                BookingSegment.status == "CONFIRMED",
            )
            .count()
        )

        if remaining == 0:
            booking.status = "CANCELLED"

        # 14. Save transaction
        db.commit()
        db.refresh(cancellation)

        return {
            "message": "Cancellation request created",
            "booking_id": booking.id,
            "booking_segment_id": segment.id,
            "cancellation_id": cancellation.id,
            "original_fare": str(original_fare),
            "cancellation_charge": str(charge),
            "estimated_refund": str(refund_amount),
            "cancellation_status": cancellation.status,
            "booking_status": booking.status,
            "refund_status": (
                "PENDING" if refund_amount > 0 else "NOT_APPLICABLE"
            ),
            "refund_is_simulated": True,
        }

    except Exception:
        db.rollback()
        raise
