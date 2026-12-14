from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, Field, field_validator


class OperatorTripCreateRequest(BaseModel):
    route_id: int = Field(gt=0)
    bus_id: int = Field(gt=0)
    departure_datetime: datetime
    arrival_datetime: datetime

    @field_validator("arrival_datetime")
    @classmethod
    def arrival_must_follow_departure(cls, value: datetime, info):
        departure = info.data.get("departure_datetime")
        if departure is not None and value <= departure:
            raise ValueError("Arrival must be after departure")
        return value


class OperatorTripStatusRequest(BaseModel):
    status: Literal["ACTIVE", "CANCELLED"]

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, value):
        return value.upper() if isinstance(value, str) else value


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
    amenities: list[str] = Field(default_factory=list)
    total_seats: int
    available_seats: int = 0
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
    availability_status: Literal["AVAILABLE", "LOCKED", "BOOKED"] = "AVAILABLE"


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
