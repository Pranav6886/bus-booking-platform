
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StopCreateRequest(BaseModel):
    city: str = Field(min_length=1, max_length=100)
    stop_name: str = Field(min_length=1, max_length=200)
    address: str = Field(min_length=1, max_length=500)
    latitude: Decimal | None = Field(default=None, ge=-90, le=90)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180)

    @field_validator("city", "stop_name", "address")
    @classmethod
    def clean_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty")
        return value

    @field_validator("city")
    @classmethod
    def normalize_city(cls, value: str) -> str:
        return value.title()


class StopResponse(BaseModel):
    id: int
    city: str
    stop_name: str
    address: str
    latitude: Decimal | None
    longitude: Decimal | None
    status: str
    reviewed_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OperatorStopRequest(BaseModel):
    stop_id: int = Field(gt=0)


class OperatorStopDecisionRequest(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]


class OperatorStopResponse(BaseModel):
    id: int
    operator_id: int
    stop_id: int
    approval_status: str
    approved_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

