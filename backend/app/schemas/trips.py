from datetime import date, datetime
from decimal import Decimal
from pydantic import BaseModel, Field


class TripSearchResult(BaseModel):
    trip_id: int
    operator_id: int
    operator_name: str
    route_id: int
    route_name: str
    source_city: str
    destination_city: str
    bus_id: int
    bus_name: str
    bus_type: str
    layout_type: str
    total_seats: int
    departure_datetime: datetime
    arrival_datetime: datetime
    fare_amount: Decimal
    currency: str = "INR"


class SeatAvailabilityItem(BaseModel):
    inventory_id: int
    bus_seat_id: int
    seat_number: str
    seat_type: str
    floor_number: int
    row_number: int
    column_number: int
    is_window: bool
    is_available: bool


class SeatAvailabilityResponse(BaseModel):
    trip_id: int
    boarding_trip_stop_id: int
    dropping_trip_stop_id: int
    seats: list[SeatAvailabilityItem]


class SeatLockRequest(BaseModel):
    trip_id: int = Field(gt=0)
    bus_seat_id: int = Field(gt=0)
    boarding_trip_stop_id: int = Field(gt=0)
    dropping_trip_stop_id: int = Field(gt=0)


class SeatLockResponse(BaseModel):
    lock_token: str
    trip_id: int
    bus_seat_id: int
    expires_at: datetime
    status: str
