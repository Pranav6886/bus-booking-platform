
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.user import User
from app.models.operator import Operator
from app.models.role import Role
from app.models.user_roles import user_roles
from app.schemas.operator import OperatorRegisterRequest


def register_operator(
    db: Session,
    operator_data: OperatorRegisterRequest,
) -> tuple[User, Operator]:

    email = str(operator_data.email).strip().lower()

    # Check whether email is already registered.
    existing_user = db.scalar(
        select(User).where(User.email == email)
    )

    if existing_user:
        raise ValueError("Email is already registered")

    # Check company name.
    existing_company = db.scalar(
        select(Operator).where(
            Operator.company_name == operator_data.company_name
        )
    )

    if existing_company:
        raise ValueError("Company name is already registered")

    # Check registration number when supplied.
    if operator_data.registration_number:
        existing_registration = db.scalar(
            select(Operator).where(
                Operator.registration_number
                == operator_data.registration_number
            )
        )

        if existing_registration:
            raise ValueError("Registration number is already registered")

    try:
        # Create operator owner account.
        new_user = User(
            first_name=operator_data.first_name,
            last_name=operator_data.last_name,
            email=email,
            mobile_number=None,
            password_hash=hash_password(operator_data.password),
            account_type="OPERATOR",
            status="ACTIVE",
        )

        db.add(new_user)
        db.flush()

        # Create company with pending approval.
        new_operator = Operator(
            primary_owner_id=new_user.id,
            owner_account_type="OPERATOR",
            company_name=operator_data.company_name,
            legal_name=operator_data.legal_name,
            registration_number=operator_data.registration_number,
            status="PENDING",
        )

        db.add(new_operator)
        owner_role = db.scalar(select(Role).where(
            Role.role_name == "OPERATOR_OWNER",
            Role.scope == "OPERATOR",
            Role.status == "ACTIVE",
        ))
        if owner_role is None:
            raise RuntimeError("Operator roles are not initialized; run database migrations first")
        db.execute(user_roles.insert().values(
            user_id=new_user.id,
            role_id=owner_role.id,
            account_type="OPERATOR",
            scope="OPERATOR",
        ))
        db.commit()

        db.refresh(new_user)
        db.refresh(new_operator)

        return new_user, new_operator

    except IntegrityError:
        db.rollback()
        raise ValueError(
            "Registration conflicts with an existing account or company"
        )

    except Exception:
        db.rollback()
        raise
