from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.operator import (
    OperatorRegisterRequest,
    OperatorRegisterResponse,
)
from app.services.operator_service import register_operator
from app.services.operator_dashboard_service import get_operator_dashboard
from app.core.permissions import require_operator_permission


router = APIRouter(
    prefix="/operators",
    tags=["Operators"],
)


# OPERATOR REGISTRATION

@router.post(
    "/register",
    response_model=OperatorRegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_new_operator(
    operator_data: OperatorRegisterRequest,
    db: Session = Depends(get_db),
):
    try:
        user, operator = register_operator(db, operator_data)

        return {
            "operator_id": operator.id,
            "owner_user_id": user.id,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "email": user.email,
            "company_name": operator.company_name,
            "legal_name": operator.legal_name,
            "registration_number": operator.registration_number,
            "status": operator.status,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )


# OPERATOR DASHBOARD PERMISSION TEST

@router.get("/dashboard/access-check")
def check_operator_dashboard_access(
    access: dict = Depends(
        require_operator_permission("DASHBOARD_VIEW")
    ),
):
    user = access["user"]

    return {
        "message": "Operator dashboard access granted",
        "user_id": user.id,
        "operator_id": access["operator_id"],
        "role_id": access["role_id"],
        "permission": "DASHBOARD_VIEW",
    }


# OPERATOR DASHBOARD

@router.get("/dashboard")
def operator_dashboard(
    access: dict = Depends(
        require_operator_permission("DASHBOARD_VIEW")
    ),
    db: Session = Depends(get_db),
):
    try:
        return get_operator_dashboard(
            db,
            access["operator_id"],
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )