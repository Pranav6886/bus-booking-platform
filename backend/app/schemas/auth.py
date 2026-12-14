
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class CustomerRegisterRequest(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("first_name", "last_name")
    @classmethod
    def validate_names(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name cannot be empty")
        return value


class CustomerRegisterResponse(BaseModel):
    id: int
    first_name: str
    last_name: str
    email: str
    account_type: str
    status: str
    mobile_number: str | None = None

    model_config = ConfigDict(from_attributes=True)


class CustomerProfileUpdateRequest(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    mobile_number: str | None = Field(default=None, min_length=7, max_length=20)

    @field_validator("first_name", "last_name")
    @classmethod
    def clean_profile_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Name cannot be empty")
        return value

    @field_validator("mobile_number")
    @classmethod
    def clean_profile_phone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if value and (len(value) > 20 or any(char not in "+0123456789 -()" for char in value)):
            raise ValueError("Enter a valid phone number")
        return value or None


class OperatorProfileResponse(BaseModel):
    user_id: int
    operator_id: int
    first_name: str
    last_name: str
    email: str
    account_type: str
    user_status: str
    company_name: str
    legal_name: str | None
    registration_number: str | None
    operator_status: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
