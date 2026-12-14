
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    decode_access_token,
)
from app.db.session import get_db
from app.models.user import User
from app.models.operator import Operator
from app.schemas.auth import (
    CustomerRegisterRequest,
    CustomerRegisterResponse,
    OperatorProfileResponse,
    LoginRequest,
    TokenResponse,
    CustomerProfileUpdateRequest,
)
from app.services.auth_service import (
    authenticate_customer,
    authenticate_admin,
    authenticate_operator,
    register_customer,
)

from sqlalchemy import select

from app.models.operator_staff import OperatorStaff
from app.models.role import Role
from app.models.user_roles import user_roles


router = APIRouter(prefix="/auth", tags=["Authentication"])

bearer_scheme = HTTPBearer(auto_error=False)


# CUSTOMER REGISTRATION

@router.post(
    "/register",
    response_model=CustomerRegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    user_data: CustomerRegisterRequest,
    db: Session = Depends(get_db),
):
    try:
        user = register_customer(db, user_data)
        return user

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )


# CUSTOMER LOGIN

@router.post("/login", response_model=TokenResponse)
def login(
    credentials: LoginRequest,
    db: Session = Depends(get_db),
):
    user = authenticate_customer(
        db,
        credentials.email,
        credentials.password,
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    access_token = create_access_token(str(user.id))

    return {
        "access_token": access_token,
        "token_type": "bearer",
    }


# ADMIN LOGIN

@router.post("/admin/login", response_model=TokenResponse)
def admin_login(
    credentials: LoginRequest,
    db: Session = Depends(get_db),
):
    admin = authenticate_admin(
        db,
        credentials.email,
        credentials.password,
    )

    if admin is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid admin credentials or insufficient permissions",
        )

    access_token = create_access_token(str(admin.id))

    return {
        "access_token": access_token,
        "token_type": "bearer",
    }


# OPERATOR LOGIN

@router.post("/operator/login", response_model=TokenResponse)
def operator_login(
    credentials: LoginRequest,
    db: Session = Depends(get_db),
):
    operator = authenticate_operator(
        db,
        credentials.email,
        credentials.password,
    )

    if operator is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials or operator company is not approved",
        )

    access_token = create_access_token(str(operator.id))

    return {
        "access_token": access_token,
        "token_type": "bearer",
    }


# SHARED TOKEN VALIDATION

def get_authenticated_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    ),
    db: Session = Depends(get_db),
) -> User:

    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(credentials.credentials)

    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.query(User).filter(User.id == user_id).first()

    if user is None or user.status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is unavailable",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


# GET CURRENT CUSTOMER

def get_current_customer(
    current_user: User = Depends(get_authenticated_user),
) -> User:

    if current_user.account_type != "CUSTOMER":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Customer account required",
        )

    return current_user


def get_optional_customer(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    if credentials is None:
        return None
    payload = decode_access_token(credentials.credentials)
    if payload is None:
        raise HTTPException(401, "Invalid or expired token", headers={"WWW-Authenticate": "Bearer"})
    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError):
        raise HTTPException(401, "Invalid token subject")
    user = db.get(User, user_id)
    if user is None or user.status != "ACTIVE":
        raise HTTPException(401, "Account is unavailable")
    if user.account_type != "CUSTOMER":
        raise HTTPException(403, "Customer account required")
    return user


# GET CURRENT APPROVED OPERATOR

def get_current_operator(
    current_user: User = Depends(get_authenticated_user),
    db: Session = Depends(get_db),
) -> User:

    if current_user.account_type != "OPERATOR":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Operator account required",
        )

    # Check whether the user is the primary owner
    owner_access = (
        db.query(Operator.id)
        .join(
            user_roles,
            (user_roles.c.user_id == current_user.id)
            & (user_roles.c.account_type == "OPERATOR")
            & (user_roles.c.scope == "OPERATOR"),
        )
        .join(
            Role,
            (Role.id == user_roles.c.role_id)
            & (Role.scope == user_roles.c.scope),
        )
        .filter(
            Operator.primary_owner_id == current_user.id,
            Operator.status == "APPROVED",
            Role.role_name == "OPERATOR_OWNER",
            Role.scope == "OPERATOR",
            Role.status == "ACTIVE",
        )
        .first()
    )

    if owner_access is not None:
        return current_user

    # Check whether the user is an active staff member
    staff_access = (
        db.query(Operator.id)
        .join(
            OperatorStaff,
            OperatorStaff.operator_id == Operator.id,
        )
        .join(
            Role,
            (Role.id == OperatorStaff.role_id)
            & (Role.scope == OperatorStaff.scope),
        )
        .filter(
            OperatorStaff.user_id == current_user.id,
            OperatorStaff.account_type == "OPERATOR",
            OperatorStaff.scope == "OPERATOR",
            OperatorStaff.status == "ACTIVE",
            Operator.status == "APPROVED",
            Role.scope == "OPERATOR",
            Role.status == "ACTIVE",
        )
        .first()
    )

    if staff_access is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No active approved operator membership found",
        )

    return current_user

# CUSTOMER PROFILE

@router.get(
    "/me",
    response_model=CustomerRegisterResponse,
)
def get_my_profile(
    current_customer: User = Depends(get_current_customer),
):
    return current_customer


@router.patch("/me", response_model=CustomerRegisterResponse)
def update_my_profile(
    data: CustomerProfileUpdateRequest,
    current_customer: User = Depends(get_current_customer),
    db: Session = Depends(get_db),
):
    changes = data.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(400, "Provide at least one profile field to update")
    for field, value in changes.items():
        setattr(current_customer, field, value)
    try:
        db.commit()
        db.refresh(current_customer)
        return current_customer
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "That phone number is already connected to another account")


# OPERATOR PROFILE

@router.get(
    "/operator/me",
    response_model=OperatorProfileResponse,
)
def get_operator_profile(
    current_operator: User = Depends(get_current_operator),
    db: Session = Depends(get_db),
):
    operator = (
        db.query(Operator)
        .filter(
            Operator.primary_owner_id == current_operator.id,
            Operator.status == "APPROVED",
        )
        .first()
    )

    if operator is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Operator profile not found",
        )

    return {
        "user_id": current_operator.id,
        "operator_id": operator.id,
        "first_name": current_operator.first_name,
        "last_name": current_operator.last_name,
        "email": current_operator.email,
        "account_type": current_operator.account_type,
        "user_status": current_operator.status,
        "company_name": operator.company_name,
        "legal_name": operator.legal_name,
        "registration_number": operator.registration_number,
        "operator_status": operator.status,
    }
