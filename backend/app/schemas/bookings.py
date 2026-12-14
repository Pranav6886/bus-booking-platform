
from decimal import Decimal
from pydantic import BaseModel, Field, ConfigDict, EmailStr, field_validator


class BookingPassengerInput(BaseModel):
    passenger_name: str = Field(min_length=2, max_length=150)
    passenger_age: int | None = Field(default=None, ge=0, le=120)
    passenger_gender: str | None = None
    lock_token: str = Field(min_length=20, max_length=100)


class BookingCreateRequest(BaseModel):
    trip_id: int = Field(gt=0)
    passengers: list[BookingPassengerInput] = Field(min_length=1, max_length=6)
    guest_email: EmailStr | None = None
    guest_mobile_number: str | None = Field(default=None, max_length=20)

    @field_validator("guest_email")
    @classmethod
    def normalize_guest_email(cls, value):
        return str(value).strip().lower() if value else value

    @field_validator("guest_mobile_number")
    @classmethod
    def normalize_guest_phone(cls, value):
        if value is None:
            return value
        value = value.strip()
        if value and any(char not in "+0123456789 -()" for char in value):
            raise ValueError("Enter a valid phone number")
        return value or None


class BookingPassengerResponse(BaseModel):
    id: int
    segment_id: int | None = None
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
    guest_access_token: str | None = None
