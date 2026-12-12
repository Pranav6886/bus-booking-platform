from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


BusType = Literal["AC", "NON_AC"]
LayoutType = Literal["SEATER", "SLEEPER", "SEMI_SLEEPER"]


class BusCreateRequest(BaseModel):
    bus_name: str = Field(min_length=1, max_length=150)
    registration_number: str = Field(min_length=1, max_length=30)
    bus_type: BusType
    layout_type: LayoutType
    total_seats: int = Field(gt=0, le=100)
    seats_per_row: Literal[3, 4] = 4
    decks: Literal[1, 2] = 1

    @field_validator("bus_name", "registration_number")
    @classmethod
    def clean_text(cls, value: str) -> str:
        value = value.strip().upper() if "registration" in cls.__name__.lower() else value.strip()
        if not value:
            raise ValueError("This field cannot be empty")
        return value

    @field_validator("bus_type", "layout_type", mode="before")
    @classmethod
    def normalize_choices(cls, value):
        return value.upper() if isinstance(value, str) else value


class BusUpdateRequest(BaseModel):
    bus_name: str | None = Field(default=None, min_length=1, max_length=150)
    registration_number: str | None = Field(default=None, min_length=1, max_length=30)
    bus_type: BusType | None = None
    layout_type: LayoutType | None = None
    total_seats: int | None = Field(default=None, gt=0, le=100)

    @field_validator("bus_name", "registration_number")
    @classmethod
    def clean_optional_text(cls, value):
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty")
        return value

    @field_validator("bus_type", "layout_type", mode="before")
    @classmethod
    def normalize_optional_choices(cls, value):
        return value.upper() if isinstance(value, str) else value


class BusStatusRequest(BaseModel):
    status: Literal["ACTIVE", "INACTIVE"]

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, value):
        return value.upper() if isinstance(value, str) else value


class BusResponse(BaseModel):
    id: int
    operator_id: int
    bus_name: str
    registration_number: str
    bus_type: str
    layout_type: str
    total_seats: int
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
