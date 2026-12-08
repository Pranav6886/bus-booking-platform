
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

    model_config = ConfigDict(from_attributes=True)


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
