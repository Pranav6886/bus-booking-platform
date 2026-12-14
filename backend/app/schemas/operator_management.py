from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator


class StaffCreateRequest(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    role: Literal["OPERATOR_MANAGER", "OPERATOR_BOOKING_AGENT", "OPERATOR_BOOKING_STAFF", "OPERATOR_ACCOUNTANT", "OPERATOR_FLEET_MANAGER"]


class StaffStatusRequest(BaseModel):
    status: Literal["ACTIVE", "INACTIVE"]


class OperatorSettingsRequest(BaseModel):
    turnaround_buffer_minutes: int = Field(ge=0, le=1440)


class CancellationSlabInput(BaseModel):
    min_hours_before_departure: int = Field(ge=0)
    max_hours_before_departure: int | None = Field(default=None, ge=1)
    charge_percentage: Decimal = Field(ge=0, le=100)
    fixed_charge: Decimal = Field(ge=0, max_digits=10, decimal_places=2)


class CancellationPolicyRequest(BaseModel):
    policy_name: str = Field(min_length=2, max_length=150)
    slabs: list[CancellationSlabInput] = Field(min_length=3, max_length=3)

    @field_validator("policy_name")
    @classmethod
    def clean_policy_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Policy name cannot be empty")
        return value

    @model_validator(mode="after")
    def validate_complete_ranges(self):
        ranges = sorted(
            (slab.min_hours_before_departure, slab.max_hours_before_departure)
            for slab in self.slabs
        )
        if ranges != [(0, 2), (2, 24), (24, None)]:
            raise ValueError("Cancellation slabs must cover 0–2, 2–24, and 24+ hours before departure")
        return self


class BusAmenitiesRequest(BaseModel):
    amenity_ids: list[int] = Field(max_length=20)
