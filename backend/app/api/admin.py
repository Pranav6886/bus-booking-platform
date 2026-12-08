
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User
from app.models.role import Role, Permission, role_permissions
from app.models.user_roles import user_roles

from app.schemas.admin import (
    OperatorDecisionRequest,
    OperatorDecisionResponse,
    PendingOperatorResponse,
    StopDecisionResponse,
)

from app.schemas.stops import (
    StopCreateRequest,
    StopResponse,
    OperatorStopResponse,
)

from app.services.admin_service import (
    decide_operator,
    get_pending_operators,
)

from app.services.stop_service import (
    create_central_stop,
    list_approved_stops,
    review_central_stop,
    list_operator_stop_requests,
    decide_operator_stop,
)


router = APIRouter(prefix="/admin", tags=["Administration"])

bearer_scheme = HTTPBearer(auto_error=False)


# ---------------------------------------------------------
# ADMIN AUTHENTICATION
# ---------------------------------------------------------

def get_current_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:

    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(credentials.credentials)

    if payload is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token",
        )

    try:
        admin_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError):
        raise HTTPException(
            status_code=401,
            detail="Invalid token subject",
        )

    admin = db.scalar(
        select(User).where(
            User.id == admin_id,
            User.account_type == "ADMIN",
            User.status == "ACTIVE",
        )
    )

    if admin is None:
        raise HTTPException(
            status_code=403,
            detail="Administrator access required",
        )

    platform_role = db.execute(
        select(Role.id)
        .join(
            user_roles,
            (user_roles.c.role_id == Role.id)
            & (user_roles.c.scope == Role.scope),
        )
        .where(
            user_roles.c.user_id == admin.id,
            user_roles.c.account_type == "ADMIN",
            user_roles.c.scope == "PLATFORM",
            Role.role_name == "PLATFORM_ADMIN",
            Role.scope == "PLATFORM",
            Role.status == "ACTIVE",
        )
    ).first()

    if platform_role is None:
        raise HTTPException(
            status_code=403,
            detail="Active PLATFORM_ADMIN role required",
        )

    return admin


# ---------------------------------------------------------
# ADMIN PERMISSION CHECK
# ---------------------------------------------------------

def require_admin_permission(permission_name: str):

    def permission_checker(
        current_admin: User = Depends(get_current_admin),
        db: Session = Depends(get_db),
    ):

        permission = db.execute(
            select(Permission.id)
            .join(
                role_permissions,
                (role_permissions.c.permission_id == Permission.id)
                & (role_permissions.c.scope == Permission.scope),
            )
            .join(
                Role,
                (Role.id == role_permissions.c.role_id)
                & (Role.scope == role_permissions.c.scope),
            )
            .join(
                user_roles,
                (user_roles.c.role_id == Role.id)
                & (user_roles.c.scope == Role.scope),
            )
            .where(
                user_roles.c.user_id == current_admin.id,
                user_roles.c.account_type == "ADMIN",
                user_roles.c.scope == "PLATFORM",
                Role.role_name == "PLATFORM_ADMIN",
                Role.status == "ACTIVE",
                Permission.permission_name == permission_name,
                Permission.scope == "PLATFORM",
                Permission.status == "ACTIVE",
            )
        ).first()

        if permission is None:
            raise HTTPException(
                status_code=403,
                detail=f"Missing platform permission: {permission_name}",
            )

        return current_admin

    return permission_checker


# ---------------------------------------------------------
# OPERATOR APPROVAL MANAGEMENT
# ---------------------------------------------------------

@router.get(
    "/operators/pending",
    response_model=list[PendingOperatorResponse],
)
def list_pending_operators(
    db: Session = Depends(get_db),
    current_admin: User = Depends(
        require_admin_permission("OPERATOR_VIEW")
    ),
):
    return get_pending_operators(db)


def process_operator_decision(
    operator_id: int,
    decision: str,
    request_data: OperatorDecisionRequest,
    db: Session,
    current_admin: User,
):
    try:
        operator, approval = decide_operator(
            db=db,
            operator_id=operator_id,
            admin_id=current_admin.id,
            decision=decision,
            remarks=request_data.remarks,
        )

        return {
            "operator_id": operator.id,
            "company_name": operator.company_name,
            "status": operator.status,
            "decision": approval.decision,
            "admin_id": approval.admin_id,
            "remarks": approval.remarks,
            "decided_at": approval.decided_at,
        }

    except ValueError as exc:
        message = str(exc)

        code = (
            status.HTTP_404_NOT_FOUND
            if message == "Operator not found"
            else status.HTTP_409_CONFLICT
        )

        raise HTTPException(
            status_code=code,
            detail=message,
        )


@router.post(
    "/operators/{operator_id}/approve",
    response_model=OperatorDecisionResponse,
)
def approve_operator(
    operator_id: int,
    request_data: OperatorDecisionRequest,
    db: Session = Depends(get_db),
    current_admin: User = Depends(
        require_admin_permission("OPERATOR_APPROVE")
    ),
):
    return process_operator_decision(
        operator_id,
        "APPROVED",
        request_data,
        db,
        current_admin,
    )


@router.post(
    "/operators/{operator_id}/reject",
    response_model=OperatorDecisionResponse,
)
def reject_operator(
    operator_id: int,
    request_data: OperatorDecisionRequest,
    db: Session = Depends(get_db),
    current_admin: User = Depends(
        require_admin_permission("OPERATOR_REJECT")
    ),
):
    return process_operator_decision(
        operator_id,
        "REJECTED",
        request_data,
        db,
        current_admin,
    )


@router.post(
    "/operators/{operator_id}/suspend",
    response_model=OperatorDecisionResponse,
)
def suspend_operator(
    operator_id: int,
    request_data: OperatorDecisionRequest,
    db: Session = Depends(get_db),
    current_admin: User = Depends(
        require_admin_permission("OPERATOR_SUSPEND")
    ),
):
    return process_operator_decision(
        operator_id,
        "SUSPENDED",
        request_data,
        db,
        current_admin,
    )


# ---------------------------------------------------------
# CENTRAL PLATFORM STOP MANAGEMENT
# ---------------------------------------------------------

@router.post(
    "/stops",
    response_model=StopResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_platform_stop(
    data: StopCreateRequest,
    db: Session = Depends(get_db),
    current_admin: User = Depends(
        require_admin_permission("STOP_CREATE")
    ),
):
    try:
        return create_central_stop(db, data)

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )


@router.get(
    "/stops/approved",
    response_model=list[StopResponse],
)
def get_platform_approved_stops(
    db: Session = Depends(get_db),
    current_admin: User = Depends(
        require_admin_permission("PLATFORM_STOP_VIEW")
    ),
):
    return list_approved_stops(db)


@router.post(
    "/stops/{stop_id}/approve",
    response_model=StopDecisionResponse,
)
def approve_platform_stop(
    stop_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(
        require_admin_permission("STOP_REVIEW")
    ),
):
    try:
        return review_central_stop(db, stop_id, "APPROVED")

    except ValueError as exc:
        message = str(exc)
        code = 404 if "not found" in message.lower() else 409

        raise HTTPException(
            status_code=code,
            detail=message,
        )


@router.post(
    "/stops/{stop_id}/reject",
    response_model=StopDecisionResponse,
)
def reject_platform_stop(
    stop_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(
        require_admin_permission("STOP_REVIEW")
    ),
):
    try:
        return review_central_stop(db, stop_id, "REJECTED")

    except ValueError as exc:
        message = str(exc)
        code = 404 if "not found" in message.lower() else 409

        raise HTTPException(
            status_code=code,
            detail=message,
        )


# ---------------------------------------------------------
# OPERATOR STOP ACCESS REQUEST REVIEW
# ---------------------------------------------------------

@router.get(
    "/operator-stop-requests/pending",
    response_model=list[OperatorStopResponse],
)
def get_pending_operator_stop_requests(
    db: Session = Depends(get_db),
    current_admin: User = Depends(
        require_admin_permission("OPERATOR_STOP_REVIEW")
    ),
):
    return list_operator_stop_requests(db)


@router.post(
    "/operator-stop-requests/{request_id}/approve",
    response_model=OperatorStopResponse,
)
def approve_operator_stop_request(
    request_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(
        require_admin_permission("OPERATOR_STOP_REVIEW")
    ),
):
    try:
        return decide_operator_stop(db, request_id, "APPROVED")

    except ValueError as exc:
        message = str(exc)
        code = 404 if "not found" in message.lower() else 409

        raise HTTPException(
            status_code=code,
            detail=message,
        )


@router.post(
    "/operator-stop-requests/{request_id}/reject",
    response_model=OperatorStopResponse,
)
def reject_operator_stop_request(
    request_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(
        require_admin_permission("OPERATOR_STOP_REVIEW")
    ),
):
    try:
        return decide_operator_stop(db, request_id, "REJECTED")

    except ValueError as exc:
        message = str(exc)
        code = 404 if "not found" in message.lower() else 409

        raise HTTPException(
            status_code=code,
            detail=message,
        )
