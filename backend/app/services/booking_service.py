
from datetime import datetime
import hashlib
import secrets
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.booking import Booking
from app.models.booking_passenger import BookingPassenger
from app.models.booking_segment import BookingSegment
from app.models.payment import Payment
from app.models.seat_allocation import SeatAllocation
from app.models.seat_lock import SeatLock
from app.models.trip import Trip
from app.models.trip_stop import TripStop
from app.models.trip_seat_inventory import TripSeatInventory
from app.models.route_fare import RouteFare

from app.services.trip_service import _segment_sequences


def create_booking(db: Session, data, customer_id: int | None, guest_email: str | None = None, guest_mobile_number: str | None = None):

    try:
        now = datetime.utcnow()

        # 1. Validate trip
        trip = (
            db.query(Trip)
            .filter(Trip.id == data.trip_id)
            .with_for_update()
            .first()
        )

        if not trip:
            raise HTTPException(status_code=404, detail="Trip not found")

        if trip.status not in {"SCHEDULED", "ACTIVE"}:
            raise HTTPException(
                status_code=400,
                detail="This trip is not available for booking"
            )

        if not data.passengers:
            raise HTTPException(
                status_code=400,
                detail="At least one passenger is required"
            )

        if customer_id is None and not guest_email:
            raise HTTPException(422, "Guest checkout requires an email address")
        guest_access_token = secrets.token_urlsafe(32) if customer_id is None else None

        # 2. Validate all seat locks
        validated_locks = []
        used_tokens = set()

        for passenger in data.passengers:

            if passenger.lock_token in used_tokens:
                raise HTTPException(
                    status_code=400,
                    detail="Duplicate seat lock token"
                )

            used_tokens.add(passenger.lock_token)

            lock = (
                db.query(SeatLock)
                .filter(
                    SeatLock.lock_token == passenger.lock_token,
                    SeatLock.trip_id == data.trip_id,
                )
                .with_for_update()
                .first()
            )

            if not lock:
                raise HTTPException(
                    status_code=404,
                    detail="Invalid seat lock"
                )

            if lock.status != "HELD" or lock.expires_at <= now:
                raise HTTPException(
                    status_code=409,
                    detail="Seat lock expired or is no longer available"
                )

            validated_locks.append(lock)

        # 3. All passengers must travel on the same segment
        first_lock = validated_locks[0]

        boarding_id = first_lock.boarding_trip_stop_id
        dropping_id = first_lock.dropping_trip_stop_id

        for lock in validated_locks:
            if (
                lock.boarding_trip_stop_id != boarding_id
                or lock.dropping_trip_stop_id != dropping_id
            ):
                raise HTTPException(
                    status_code=400,
                    detail="All passengers must travel on the same segment"
                )

        # 4. Validate stop sequence
        _segment_sequences(
            db,
            data.trip_id,
            boarding_id,
            dropping_id
        )

        boarding_stop = (
            db.query(TripStop)
            .filter(
                TripStop.id == boarding_id,
                TripStop.trip_id == data.trip_id
            )
            .first()
        )

        dropping_stop = (
            db.query(TripStop)
            .filter(
                TripStop.id == dropping_id,
                TripStop.trip_id == data.trip_id
            )
            .first()
        )

        if not boarding_stop or not dropping_stop:
            raise HTTPException(
                status_code=400,
                detail="Invalid boarding or dropping stop"
            )

        # 5. Calculate fare from route fare table
        fare = (
            db.query(RouteFare)
            .filter(
                RouteFare.route_id == trip.route_id,
                RouteFare.boarding_route_stop_id
                == boarding_stop.route_stop_id,
                RouteFare.dropping_route_stop_id
                == dropping_stop.route_stop_id,
            )
            .first()
        )

        if not fare:
            raise HTTPException(
                status_code=400,
                detail="Fare not configured for this journey"
            )

        fare_amount = fare.fare_amount
        total_fare = fare_amount * len(data.passengers)

        # 6. Create booking
        booking = Booking(
            customer_id=customer_id,
            guest_email=guest_email if customer_id is None else None,
            guest_mobile_number=guest_mobile_number if customer_id is None else None,
            guest_access_token_hash=hashlib.sha256(guest_access_token.encode()).hexdigest() if guest_access_token else None,
            trip_id=data.trip_id,
            booking_reference="BK" + uuid4().hex[:12].upper(),
            status="PENDING",
            total_fare=total_fare,
            currency="INR",
        )

        db.add(booking)
        db.flush()

        # 7. Create passenger, segment and seat allocation records
        created_passengers = []

        for passenger_input, lock in zip(
            data.passengers,
            validated_locks
        ):

            inventory = (
                db.query(TripSeatInventory)
                .filter(
                    TripSeatInventory.id == lock.inventory_id,
                    TripSeatInventory.trip_id == data.trip_id,
                )
                .with_for_update()
                .first()
            )

            if not inventory:
                raise HTTPException(
                    status_code=400,
                    detail="Seat inventory not found"
                )

            passenger = BookingPassenger(
                booking_id=booking.id,
                passenger_name=passenger_input.passenger_name,
                passenger_age=passenger_input.passenger_age,
                passenger_gender=passenger_input.passenger_gender,
                fare_amount=fare_amount,
            )

            db.add(passenger)
            db.flush()

            segment = BookingSegment(
                booking_id=booking.id,
                passenger_id=passenger.id,
                trip_id=data.trip_id,
                bus_seat_id=inventory.bus_seat_id,
                boarding_trip_stop_id=boarding_id,
                dropping_trip_stop_id=dropping_id,
                fare_amount=fare_amount,
                currency="INR",
                status="PENDING",
            )

            db.add(segment)
            db.flush()

            allocation = SeatAllocation(
                booking_segment_id=segment.id,
                inventory_id=inventory.id,
                trip_id=data.trip_id,
                bus_seat_id=inventory.bus_seat_id,
                status="ACTIVE",
            )

            db.add(allocation)

            # Convert the temporary seat lock
            lock.status = "CONVERTED"

            created_passengers.append({
                "id": passenger.id,
                "segment_id": segment.id,
                "passenger_name": passenger.passenger_name,
                "passenger_age": passenger.passenger_age,
                "passenger_gender": passenger.passenger_gender,
                "fare_amount": passenger.fare_amount,
            })

        # 8. Create payment record
        payment = Payment(
            booking_id=booking.id,
            amount=total_fare,
            currency="INR",
            status="CREATED",
        )

        db.add(payment)
        db.flush()

        db.commit()
        db.refresh(booking)
        db.refresh(payment)

        return {
            "id": booking.id,
            "booking_reference": booking.booking_reference,
            "trip_id": booking.trip_id,
            "status": booking.status,
            "total_fare": booking.total_fare,
            "currency": booking.currency,
            "payment_id": payment.id,
            "payment_status": payment.status,
            "passengers": created_passengers,
            "guest_access_token": guest_access_token,
        }

    except Exception:
        db.rollback()
        raise
