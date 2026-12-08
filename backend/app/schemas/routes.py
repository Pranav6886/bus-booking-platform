
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


RouteStatus = Literal["DRAFT", "ACTIVE", "INACTIVE"]


class RouteCreateRequest(BaseModel):
    route_name: str = Field(min_length=1, max_length=150)
    source_city: str = Field(min_length=1, max_length=100)
    destination_city: str = Field(min_length=1, max_length=100)

    @field_validator("route_name", "source_city", "destination_city")
    @classmethod
    def clean_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty")
        return value

    @field_validator("source_city", "destination_city")
    @classmethod
    def normalize_city(cls, value: str) -> str:
        return value.strip().title()


class RouteUpdateRequest(BaseModel):
    route_name: str | None = Field(default=None, min_length=1, max_length=150)
    source_city: str | None = Field(default=None, min_length=1, max_length=100)
    destination_city: str | None = Field(default=None, min_length=1, max_length=100)

    @field_validator("route_name", "source_city", "destination_city")
    @classmethod
    def clean_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty")
        return value


class RouteStatusRequest(BaseModel):
    status: Literal["ACTIVE", "INACTIVE"]


class RouteResponse(BaseModel):
    id: int
    operator_id: int
    route_name: str
    source_city: str
    destination_city: str
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RouteStopCreateRequest(BaseModel):
    stop_id: int = Field(gt=0)
    stop_sequence: int = Field(gt=0)
    is_boarding_allowed: bool = True
    is_dropping_allowed: bool = True


class RouteStopUpdateRequest(BaseModel):
    stop_sequence: int | None = Field(default=None, gt=0)
    is_boarding_allowed: bool | None = None
    is_dropping_allowed: bool | None = None


class RouteStopResponse(BaseModel):
    id: int
    operator_id: int
    route_id: int
    stop_id: int
    stop_sequence: int
    is_boarding_allowed: bool
    is_dropping_allowed: bool

    model_config = ConfigDict(from_attributes=True)


class RouteFareCreateRequest(BaseModel):
    boarding_route_stop_id: int = Field(gt=0)
    dropping_route_stop_id: int = Field(gt=0)
    fare_amount: Decimal = Field(gt=0, max_digits=10, decimal_places=2)


class RouteFareResponse(BaseModel):
    id: int
    route_id: int
    boarding_route_stop_id: int
    dropping_route_stop_id: int
    fare_amount: Decimal
    currency: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
