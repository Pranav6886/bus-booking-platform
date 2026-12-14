from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models.user import User
from app.models.role import Role
from app.models.operator import Operator
from app.models.user_roles import user_roles
from app.models.operator_staff import OperatorStaff
from app.schemas.auth import CustomerRegisterRequest


def register_customer(
    db: Session,
    user_data: CustomerRegisterRequest,
) -> User:
    """Create a new customer account."""

    normalized_email = user_data.email.strip().lower()

    existing_user = db.scalar(
        select(User).where(User.email == normalized_email)
    )

    if existing_user:
        raise ValueError("Email is already registered")

    new_user = User(
        first_name=user_data.first_name,
        last_name=user_data.last_name,
        email=normalized_email,
        mobile_number=None,
        password_hash=hash_password(user_data.password),
        account_type="CUSTOMER",
        status="ACTIVE",
    )

    try:
        db.add(new_user)
        db.commit()
        db.refresh(new_user)

    except IntegrityError:
        db.rollback()
        raise ValueError("Unable to register customer with these details")

    return new_user


def authenticate_customer(
    db: Session,
    email: str,
    password: str,
) -> User | None:
    """Authenticate an active customer."""

    normalized_email = email.strip().lower()

    user = db.scalar(
        select(User).where(
            User.email == normalized_email,
            User.account_type == "CUSTOMER",
        )
    )

    if user is None or user.status != "ACTIVE":
        return None

    if not user.password_hash:
        return None

    if not verify_password(password, user.password_hash):
        return None

    return user


def authenticate_admin(
    db: Session,
    email: str,
    password: str,
) -> User | None:
    """Authenticate an active platform administrator."""

    normalized_email = email.strip().lower()

    user = db.scalar(
        select(User).where(
            User.email == normalized_email,
            User.account_type == "ADMIN",
            User.status == "ACTIVE",
        )
    )

    if user is None or not user.password_hash:
        return None

    if not verify_password(password, user.password_hash):
        return None

    admin_role = db.scalar(
        select(Role.id)
        .join(
            user_roles,
            (user_roles.c.role_id == Role.id)
            & (user_roles.c.scope == Role.scope),
        )
        .where(
            user_roles.c.user_id == user.id,
            user_roles.c.account_type == "ADMIN",
            user_roles.c.scope == "PLATFORM",
            Role.role_name == "PLATFORM_ADMIN",
            Role.scope == "PLATFORM",
            Role.status == "ACTIVE",
        )
    )

    if admin_role is None:
        return None

    return user


def authenticate_operator(
    db: Session,
    email: str,
    password: str,
) -> User | None:
    """Authenticate an operator only after company approval."""

    normalized_email = email.strip().lower()

    user = db.scalar(select(User).where(
        User.email == normalized_email,
        User.account_type == "OPERATOR",
        User.status == "ACTIVE",
    ))

    if user is None or not user.password_hash:
        return None

    if not verify_password(password, user.password_hash):
        return None

    approved_owner = db.scalar(
        select(Operator.id)
        .join(user_roles, user_roles.c.user_id == Operator.primary_owner_id)
        .join(Role, (Role.id == user_roles.c.role_id) & (Role.scope == user_roles.c.scope))
        .where(
            Operator.primary_owner_id == user.id,
            Operator.status == "APPROVED",
            user_roles.c.account_type == "OPERATOR",
            user_roles.c.scope == "OPERATOR",
            Role.role_name == "OPERATOR_OWNER",
            Role.status == "ACTIVE",
        )
    )
    approved_staff = db.scalar(
        select(OperatorStaff.id)
        .join(Operator, Operator.id == OperatorStaff.operator_id)
        .join(Role, (Role.id == OperatorStaff.role_id) & (Role.scope == OperatorStaff.scope))
        .where(
            OperatorStaff.user_id == user.id,
            OperatorStaff.status == "ACTIVE",
            Operator.status == "APPROVED",
            Role.status == "ACTIVE",
            Role.scope == "OPERATOR",
        )
    )
    if approved_owner is None and approved_staff is None:
        return None

    return user
