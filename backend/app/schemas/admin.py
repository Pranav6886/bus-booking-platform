
from datetime import datetime

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator


class OperatorDecisionRequest(BaseModel):
    remarks: str | None = Field(default=None, max_length=2000)

    @field_validator("remarks")
    @classmethod
    def validate_remarks(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class PendingOperatorResponse(BaseModel):
    id: int
    primary_owner_id: int
    company_name: str
    legal_name: str | None
    registration_number: str | None
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OperatorDecisionResponse(BaseModel):
    operator_id: int
    company_name: str
    status: str
    decision: str
    admin_id: int
    remarks: str | None
    decided_at: datetime

    model_config = ConfigDict(from_attributes=True)


class StopReviewRequest(BaseModel):
    remarks: str | None = Field(default=None, max_length=2000)

    @field_validator("remarks")
    @classmethod
    def clean_remarks(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class StopDecisionResponse(BaseModel):
    id: int
    city: str
    stop_name: str
    address: str
    status: str
    reviewed_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserStatusRequest(BaseModel):
    status: Literal["ACTIVE", "INACTIVE", "BLOCKED"]

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, value):
        return value.upper() if isinstance(value, str) else value
