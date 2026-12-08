
from decimal import Decimal
from pydantic import BaseModel, Field, ConfigDict


class BookingPassengerInput(BaseModel):
    passenger_name: str = Field(min_length=2, max_length=150)
    passenger_age: int | None = Field(default=None, ge=0, le=120)
    passenger_gender: str | None = None
    lock_token: str = Field(min_length=20, max_length=100)


class BookingCreateRequest(BaseModel):
    trip_id: int = Field(gt=0)
    passengers: list[BookingPassengerInput] = Field(min_length=1, max_length=6)


class BookingPassengerResponse(BaseModel):
    id: int
    passenger_name: str
    passenger_age: int | None
    passenger_gender: str | None
    fare_amount: Decimal

    model_config = ConfigDict(from_attributes=True)


class BookingCreateResponse(BaseModel):
    id: int
    booking_reference: str
    trip_id: int
    status: str
    total_fare: Decimal
    currency: str
    payment_id: int
    payment_status: str
    passengers: list[BookingPassengerResponse]
