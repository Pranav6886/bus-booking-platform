from datetime import datetime, timedelta
import unittest

from fastapi import HTTPException
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.api.payments import MockPaymentRequest, process_mock_payment
from app.db.session import Base
from app.models.booking import Booking
from app.models.booking_segment import BookingSegment
from app.models.bus import Bus
from app.models.operator import Operator
from app.models.operator_settings import OperatorSettings
from app.models.operator_cancellation_policy import OperatorCancellationPolicy
from app.models.cancellation_policy_slab import CancellationPolicySlab
from app.models.payment import Payment
from app.models.refund import Refund
from app.models.operator_stop import OperatorStop
from app.models.route import Route
from app.models.route_fare import RouteFare
from app.models.route_stop import RouteStop
from app.models.stop import Stop
from app.models.trip import Trip
from app.models.trip_seat_inventory import TripSeatInventory
from app.models.trip_stop import TripStop
from app.models.user import User
from app.schemas.bookings import BookingCreateRequest, BookingPassengerInput
from app.schemas.bus import BusCreateRequest
from app.schemas.trips import OperatorTripCreateRequest, SeatLockRequest
from app.services.booking_service import create_booking
from app.services.bus_service import create_bus
from app.services.cancellation_service import cancel_booking_segment
from app.services.ticket_service import generate_ticket_pdf
from app.services.trip_service import create_operator_trip, create_seat_lock, list_seats, search_trips


class BookingWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")

        @event.listens_for(self.engine, "connect")
        def enable_foreign_keys(connection, _):
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.customer = User(
            first_name="Test", last_name="Customer", email="customer@example.test",
            password_hash="test-hash", account_type="CUSTOMER", status="ACTIVE",
        )
        self.operator_owner = User(
            first_name="Test", last_name="Operator", email="operator@example.test",
            password_hash="test-hash", account_type="OPERATOR", status="ACTIVE",
        )
        self.db.add_all([self.customer, self.operator_owner])
        self.db.flush()
        self.operator = Operator(
            primary_owner_id=self.operator_owner.id,
            owner_account_type="OPERATOR",
            company_name="Test Coach Company",
            status="APPROVED",
        )
        self.db.add(self.operator)
        self.db.flush()
        self.stops = [
            Stop(city="Mumbai", stop_name="Mumbai Central", address="Mumbai", status="APPROVED", reviewed_at=datetime.utcnow()),
            Stop(city="Pune", stop_name="Pune Station", address="Pune", status="APPROVED", reviewed_at=datetime.utcnow()),
        ]
        self.db.add_all(self.stops)
        self.db.flush()
        for stop in self.stops:
            self.db.add(OperatorStop(operator_id=self.operator.id, stop_id=stop.id, approval_status="APPROVED", approved_at=datetime.utcnow()))
        self.route = Route(
            operator_id=self.operator.id, route_name="Mumbai to Pune",
            source_city="Mumbai", destination_city="Pune", status="ACTIVE",
        )
        self.db.add(self.route)
        self.db.flush()
        self.route_stops = [
            RouteStop(operator_id=self.operator.id, route_id=self.route.id, stop_id=self.stops[0].id, stop_sequence=1),
            RouteStop(operator_id=self.operator.id, route_id=self.route.id, stop_id=self.stops[1].id, stop_sequence=2),
        ]
        self.db.add_all(self.route_stops)
        self.db.flush()
        self.db.add(RouteFare(
            route_id=self.route.id,
            boarding_route_stop_id=self.route_stops[0].id,
            dropping_route_stop_id=self.route_stops[1].id,
            fare_amount=500,
            currency="INR",
        ))
        self.bus = create_bus(self.db, self.operator.id, BusCreateRequest(
            bus_name="Test Express", registration_number="TST-1234",
            bus_type="AC", layout_type="SEATER", total_seats=8,
            seats_per_row=4, decks=1,
        ))
        self.bus.status = "ACTIVE"
        self.db.commit()
        self.departure = datetime.utcnow() + timedelta(days=2)
        self.arrival = self.departure + timedelta(hours=4)
        self.trip = create_operator_trip(self.db, self.operator.id, OperatorTripCreateRequest(
            route_id=self.route.id, bus_id=self.bus.id,
            departure_datetime=self.departure, arrival_datetime=self.arrival,
        ))
        self.trip_stops = list(self.db.scalars(
            select(TripStop).where(TripStop.trip_id == self.trip.id).order_by(TripStop.stop_sequence)
        ))

    def tearDown(self):
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def _lock(self, bus_seat_id):
        return create_seat_lock(self.db, SeatLockRequest(
            trip_id=self.trip.id,
            bus_seat_id=bus_seat_id,
            boarding_trip_stop_id=self.trip_stops[0].id,
            dropping_trip_stop_id=self.trip_stops[1].id,
        ))

    def _book(self, lock_token):
        return create_booking(self.db, BookingCreateRequest(
            trip_id=self.trip.id,
            passengers=[BookingPassengerInput(
                passenger_name="Sample Passenger", passenger_age=32,
                passenger_gender="OTHER", lock_token=lock_token,
            )],
        ), self.customer.id)

    def test_trip_creation_materializes_stops_and_seat_inventory(self):
        self.assertEqual(self.db.scalar(select(func.count(TripStop.id)).where(TripStop.trip_id == self.trip.id)), 2)
        self.assertEqual(self.db.scalar(select(func.count(TripSeatInventory.id)).where(TripSeatInventory.trip_id == self.trip.id)), 8)
        results = search_trips(self.db, "Mumbai", "Pune", self.departure.date())
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["available_seats"], 8)
        by_stop = search_trips(self.db, "Mumbai Central", "Pune Station", self.departure.date())
        self.assertEqual([item["trip_id"] for item in by_stop], [self.trip.id])
        self.assertEqual(search_trips(self.db, "Mumbai", "Pune", self.departure.date(), passenger_count=9), [])

    def test_overlapping_seat_lock_is_rejected(self):
        seat_id = self.db.scalar(select(app.models.BusSeat.id).where(app.models.BusSeat.bus_id == self.bus.id).limit(1))
        self._lock(seat_id)
        with self.assertRaises(HTTPException) as result:
            self._lock(seat_id)
        self.assertEqual(result.exception.status_code, 409)
        available = list_seats(self.db, self.trip.id, self.trip_stops[0].id, self.trip_stops[1].id)
        self.assertEqual(sum(seat["availability_status"] == "LOCKED" for seat in available), 1)

    def test_trip_schedule_respects_bus_turnaround_buffer(self):
        self.db.add(OperatorSettings(operator_id=self.operator.id, turnaround_buffer_minutes=120))
        self.db.commit()
        with self.assertRaises(HTTPException) as result:
            create_operator_trip(self.db, self.operator.id, OperatorTripCreateRequest(
                route_id=self.route.id, bus_id=self.bus.id,
                departure_datetime=self.departure + timedelta(hours=1),
                arrival_datetime=self.arrival + timedelta(hours=1),
            ))
        self.assertEqual(result.exception.status_code, 409)

    def test_abandoned_demo_payment_expires_and_releases_seat(self):
        seat_id = self.db.scalar(select(app.models.BusSeat.id).where(app.models.BusSeat.bus_id == self.bus.id).limit(1))
        lock = self._lock(seat_id)
        booking_result = self._book(lock.lock_token)
        payment = self.db.get(Payment, booking_result["payment_id"])
        payment.created_at = datetime.utcnow() - timedelta(minutes=6)
        self.db.commit()
        available = list_seats(self.db, self.trip.id, self.trip_stops[0].id, self.trip_stops[1].id)
        self.assertTrue(next(seat for seat in available if seat["bus_seat_id"] == seat_id)["is_available"])
        self.assertEqual(self.db.get(Booking, booking_result["id"]).status, "FAILED")
        self.assertEqual(self.db.get(Payment, payment.id).status, "FAILED")

    def test_cancellation_uses_policy_snapshot_and_creates_simulated_refund(self):
        policy = OperatorCancellationPolicy(operator_id=self.operator.id, policy_name="Standard", status="ACTIVE")
        self.db.add(policy); self.db.flush()
        self.db.add_all([
            CancellationPolicySlab(policy_id=policy.id, min_hours_before_departure=0, max_hours_before_departure=2, charge_percentage=50, fixed_charge=0),
            CancellationPolicySlab(policy_id=policy.id, min_hours_before_departure=2, max_hours_before_departure=24, charge_percentage=25, fixed_charge=0),
            CancellationPolicySlab(policy_id=policy.id, min_hours_before_departure=24, max_hours_before_departure=None, charge_percentage=0, fixed_charge=0),
        ]); self.db.commit()
        seat_id = self.db.scalar(select(app.models.BusSeat.id).where(app.models.BusSeat.bus_id == self.bus.id).limit(1))
        booking = self._book(self._lock(seat_id).lock_token)
        process_mock_payment(booking["payment_id"], MockPaymentRequest(outcome="SUCCESS"), self.db, self.customer)
        segment_id = self.db.scalar(select(BookingSegment.id).where(BookingSegment.booking_id == booking["id"]))
        result = cancel_booking_segment(self.db, booking["id"], segment_id, self.customer.id, "Test cancellation")
        self.assertTrue(result["refund_is_simulated"])
        self.assertEqual(result["estimated_refund"], "500.00")
        self.assertEqual(self.db.get(Booking, booking["id"]).status, "CANCELLED")
        self.assertEqual(self.db.scalar(select(Refund.status)), "PENDING")

    def test_guest_checkout_payment_ticket_and_cancellation(self):
        policy = OperatorCancellationPolicy(operator_id=self.operator.id, policy_name="Standard", status="ACTIVE")
        self.db.add(policy); self.db.flush()
        self.db.add_all([
            CancellationPolicySlab(policy_id=policy.id, min_hours_before_departure=0, max_hours_before_departure=2, charge_percentage=50, fixed_charge=0),
            CancellationPolicySlab(policy_id=policy.id, min_hours_before_departure=2, max_hours_before_departure=24, charge_percentage=25, fixed_charge=0),
            CancellationPolicySlab(policy_id=policy.id, min_hours_before_departure=24, max_hours_before_departure=None, charge_percentage=0, fixed_charge=0),
        ]); self.db.commit()
        seat_id = self.db.scalar(select(app.models.BusSeat.id).where(app.models.BusSeat.bus_id == self.bus.id).limit(1))
        lock = self._lock(seat_id)
        guest_booking = create_booking(
            self.db,
            BookingCreateRequest(
                trip_id=self.trip.id,
                guest_email="guest@example.com",
                passengers=[BookingPassengerInput(
                    passenger_name="Guest Passenger", passenger_age=30,
                    passenger_gender="OTHER", lock_token=lock.lock_token,
                )],
            ),
            None,
            guest_email="guest@example.com",
        )
        self.assertTrue(guest_booking["guest_access_token"])
        result = process_mock_payment(
            guest_booking["payment_id"],
            MockPaymentRequest(outcome="SUCCESS", guest_access_token=guest_booking["guest_access_token"]),
            self.db,
            None,
        )
        self.assertEqual(result["booking_status"], "CONFIRMED")
        stored = self.db.get(Booking, guest_booking["id"])
        self.assertIsNone(stored.customer_id)
        self.assertEqual(stored.guest_email, "guest@example.com")
        self.assertGreater(len(generate_ticket_pdf(self.db, stored.id).getvalue()), 1000)
        segment_id = self.db.scalar(select(BookingSegment.id).where(BookingSegment.booking_id == stored.id))
        cancellation = cancel_booking_segment(
            self.db, stored.id, segment_id, guest_access_token=guest_booking["guest_access_token"],
        )
        self.assertEqual(cancellation["cancellation_status"], "REQUESTED")

    def test_failed_payment_releases_seats_and_success_creates_ticket(self):
        seat_ids = list(self.db.scalars(select(app.models.BusSeat.id).where(app.models.BusSeat.bus_id == self.bus.id).order_by(app.models.BusSeat.id).limit(2)))
        lock = self._lock(seat_ids[0])
        failed_booking = self._book(lock.lock_token)
        failed_result = process_mock_payment(failed_booking["payment_id"], MockPaymentRequest(outcome="FAILED"), self.db, self.customer)
        self.assertEqual(failed_result["booking_status"], "FAILED")
        self.assertEqual(failed_result["payment_status"], "FAILED")

        available_after_failure = list_seats(self.db, self.trip.id, self.trip_stops[0].id, self.trip_stops[1].id)
        self.assertTrue(next(seat for seat in available_after_failure if seat["bus_seat_id"] == seat_ids[0])["is_available"])

        success_lock = self._lock(seat_ids[1])
        confirmed_booking = self._book(success_lock.lock_token)
        success_result = process_mock_payment(confirmed_booking["payment_id"], MockPaymentRequest(outcome="SUCCESS"), self.db, self.customer)
        self.assertEqual(success_result["booking_status"], "CONFIRMED")
        stored_booking = self.db.get(Booking, confirmed_booking["id"])
        self.assertEqual(stored_booking.status, "CONFIRMED")
        self.assertEqual(self.db.scalar(select(BookingSegment.status).where(BookingSegment.booking_id == stored_booking.id)), "CONFIRMED")
        ticket = generate_ticket_pdf(self.db, stored_booking.id)
        self.assertGreater(len(ticket.getvalue()), 1000)


if __name__ == "__main__":
    unittest.main()
