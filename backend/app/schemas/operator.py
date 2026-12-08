
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class OperatorRegisterRequest(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    company_name: str = Field(min_length=1, max_length=150)
    legal_name: str | None = Field(default=None, max_length=200)
    registration_number: str | None = Field(default=None, max_length=100)

    @field_validator("first_name", "last_name", "company_name")
    @classmethod
    def validate_required_names(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty")
        return value

    @field_validator("legal_name", "registration_number")
    @classmethod
    def clean_optional_fields(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class OperatorRegisterResponse(BaseModel):
    operator_id: int
    owner_user_id: int
    first_name: str
    last_name: str
    email: str
    company_name: str
    legal_name: str | None
    registration_number: str | None
    status: str

    model_config = ConfigDict(from_attributes=True)
