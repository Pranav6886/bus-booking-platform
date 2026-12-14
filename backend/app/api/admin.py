
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User
from app.models.operator import Operator
from app.models.bus import Bus
from app.models.route import Route
from app.models.trip import Trip
from app.models.booking import Booking
from app.models.payment import Payment
from app.models.refund import Refund
from app.models.operator_document import OperatorDocument
from app.models.amenity import Amenity
from app.core.config import settings
from app.schemas.bus import BusStatusRequest
from app.schemas.routes import RouteStatusRequest
from app.schemas.trips import OperatorTripStatusRequest
from app.models.role import Role, Permission, role_permissions
from app.models.user_roles import user_roles

from app.schemas.admin import (
    OperatorDecisionRequest,
    OperatorDecisionResponse,
    PendingOperatorResponse,
    StopDecisionResponse,
    UserStatusRequest,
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
    list_pending_stops,
    review_central_stop,
    list_operator_stop_requests,
    decide_operator_stop,
)


router = APIRouter(prefix="/admin", tags=["Administration"])


class DocumentReviewRequest(BaseModel):
    status: Literal["VERIFIED", "REJECTED"]
    rejection_reason: str | None = Field(default=None, max_length=500)


class AmenityCreateRequest(BaseModel):
    amenity_name: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=255)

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


@router.get("/dashboard")
def get_platform_dashboard(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin_permission("PLATFORM_DASHBOARD_VIEW")),
):
    return {
        "customers": db.scalar(select(func.count(User.id)).where(User.account_type == "CUSTOMER")) or 0,
        "operators": db.scalar(select(func.count(Operator.id))) or 0,
        "pending_operators": db.scalar(select(func.count(Operator.id)).where(Operator.status == "PENDING")) or 0,
        "buses": db.scalar(select(func.count(Bus.id))) or 0,
        "routes": db.scalar(select(func.count(Route.id))) or 0,
        "trips": db.scalar(select(func.count(Trip.id))) or 0,
        "bookings": db.scalar(select(func.count(Booking.id))) or 0,
        "payments": db.scalar(select(func.count(Payment.id))) or 0,
        "pending_refunds": db.scalar(select(func.count(Refund.id)).where(Refund.status == "PENDING")) or 0,
    }


@router.get("/documents")
def list_operator_documents(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin_permission("DOCUMENT_REVIEW")),
):
    rows = db.execute(
        select(OperatorDocument, Operator.company_name)
        .join(Operator, Operator.id == OperatorDocument.operator_id)
        .order_by(OperatorDocument.uploaded_at.desc()).limit(200)
    ).all()
    return [{"id": item.id, "operator_id": item.operator_id, "company_name": company,
             "document_type": item.document_type, "verification_status": item.verification_status,
             "uploaded_at": item.uploaded_at, "rejection_reason": item.rejection_reason}
            for item, company in rows]


@router.get("/documents/{document_id}/file")
def download_operator_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin_permission("DOCUMENT_REVIEW")),
):
    item = db.get(OperatorDocument, document_id)
    if item is None:
        raise HTTPException(404, "Document not found")
    root = Path(settings.DOCUMENT_STORAGE_DIR).resolve()
    path = (root / item.storage_key).resolve()
    if root not in path.parents or not path.is_file():
        raise HTTPException(404, "Document file not found")
    media_type = {".pdf": "application/pdf", ".jpg": "image/jpeg", ".png": "image/png"}.get(path.suffix.lower())
    if not media_type:
        raise HTTPException(415, "Unsupported document type")
    return FileResponse(path, media_type=media_type, filename=f"operator-document-{item.id}{path.suffix.lower()}")


@router.patch("/documents/{document_id}/review")
def review_operator_document(
    document_id: int,
    data: DocumentReviewRequest,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin_permission("DOCUMENT_REVIEW")),
):
    item = db.get(OperatorDocument, document_id)
    if item is None:
        raise HTTPException(404, "Document not found")
    if item.verification_status != "PENDING":
        raise HTTPException(409, "Only pending documents can be reviewed")
    reason = (data.rejection_reason or "").strip()
    if data.status == "REJECTED" and not reason:
        raise HTTPException(422, "A rejection reason is required")
    item.verification_status = data.status
    item.reviewed_by_admin_id = current_admin.id
    item.reviewer_account_type = "ADMIN"
    item.reviewed_at = datetime.utcnow()
    item.rejection_reason = reason if data.status == "REJECTED" else None
    db.commit()
    return {"id": item.id, "verification_status": item.verification_status,
            "rejection_reason": item.rejection_reason}


@router.get("/amenities")
def list_platform_amenities(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin_permission("AMENITY_MANAGE")),
):
    return db.scalars(select(Amenity).order_by(Amenity.amenity_name)).all()


@router.post("/amenities", status_code=201)
def create_platform_amenity(
    data: AmenityCreateRequest,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin_permission("AMENITY_MANAGE")),
):
    name = data.amenity_name.strip()
    if db.scalar(select(Amenity.id).where(Amenity.amenity_name.ilike(name))) is not None:
        raise HTTPException(409, "Amenity already exists")
    item = Amenity(amenity_name=name, description=data.description.strip() if data.description else None)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.patch("/amenities/{amenity_id}/status")
def update_platform_amenity_status(
    amenity_id: int,
    data: BusStatusRequest,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin_permission("AMENITY_MANAGE")),
):
    item = db.get(Amenity, amenity_id)
    if item is None:
        raise HTTPException(404, "Amenity not found")
    item.status = data.status
    db.commit()
    return {"id": item.id, "status": item.status}


@router.get("/operators")
def list_all_operators(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin_permission("OPERATOR_VIEW")),
):
    operators = db.scalars(select(Operator).order_by(Operator.created_at.desc())).all()
    return [{"id": x.id, "company_name": x.company_name, "legal_name": x.legal_name,
             "registration_number": x.registration_number, "status": x.status,
             "created_at": x.created_at} for x in operators]


@router.get("/users")
def list_platform_users(
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin_permission("USER_VIEW")),
):
    limit = max(1, min(limit, 100)); offset = max(0, offset)
    users = db.scalars(select(User).order_by(User.id.desc()).offset(offset).limit(limit)).all()
    return [{"id": x.id, "first_name": x.first_name, "last_name": x.last_name,
             "email": x.email, "account_type": x.account_type, "status": x.status,
             "created_at": x.created_at} for x in users]


@router.patch("/users/{user_id}/status")
def update_platform_user_status(
    user_id: int,
    data: UserStatusRequest,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin_permission("USER_STATUS_UPDATE")),
):
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(404, "User not found")
    if target.account_type == "ADMIN":
        raise HTTPException(403, "Administrator accounts cannot be changed from this screen")
    target.status = data.status
    db.commit(); db.refresh(target)
    return {"id": target.id, "status": target.status}


@router.get("/buses")
def list_platform_buses(db: Session = Depends(get_db), current_admin: User = Depends(require_admin_permission("PLATFORM_DATA_VIEW"))):
    return [{"id": x.id, "operator_id": x.operator_id, "bus_name": x.bus_name,
             "registration_number": x.registration_number, "bus_type": x.bus_type,
             "layout_type": x.layout_type, "total_seats": x.total_seats, "status": x.status}
            for x in db.scalars(select(Bus).order_by(Bus.id.desc()).limit(100))]


@router.patch("/buses/{bus_id}/status")
def set_platform_bus_status(bus_id: int, data: BusStatusRequest, db: Session = Depends(get_db), current_admin: User = Depends(require_admin_permission("PLATFORM_DATA_MANAGE"))):
    bus = db.get(Bus, bus_id)
    if bus is None:
        raise HTTPException(404, "Bus not found")
    bus.status = data.status
    db.commit(); db.refresh(bus)
    return {"id": bus.id, "status": bus.status}


@router.get("/stops/pending", response_model=list[StopResponse])
def get_pending_platform_stops(db: Session = Depends(get_db), current_admin: User = Depends(require_admin_permission("STOP_REVIEW"))):
    return list_pending_stops(db)


@router.get("/routes")
def list_platform_routes(db: Session = Depends(get_db), current_admin: User = Depends(require_admin_permission("PLATFORM_DATA_VIEW"))):
    return [{"id": x.id, "operator_id": x.operator_id, "route_name": x.route_name,
             "source_city": x.source_city, "destination_city": x.destination_city, "status": x.status}
            for x in db.scalars(select(Route).order_by(Route.id.desc()).limit(100))]


@router.patch("/routes/{route_id}/status")
def set_platform_route_status(route_id: int, data: RouteStatusRequest, db: Session = Depends(get_db), current_admin: User = Depends(require_admin_permission("PLATFORM_DATA_MANAGE"))):
    route = db.get(Route, route_id)
    if route is None:
        raise HTTPException(404, "Route not found")
    from app.services.route_service import update_route_status
    try:
        return update_route_status(db, route, data.status)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.get("/trips")
def list_platform_trips(db: Session = Depends(get_db), current_admin: User = Depends(require_admin_permission("PLATFORM_DATA_VIEW"))):
    return [{"id": x.id, "operator_id": x.operator_id, "route_id": x.route_id,
             "bus_id": x.bus_id, "service_date": x.service_date,
             "departure_datetime": x.departure_datetime.replace(tzinfo=timezone.utc), "arrival_datetime": x.arrival_datetime.replace(tzinfo=timezone.utc),
             "status": x.status}
            for x in db.scalars(select(Trip).order_by(Trip.departure_datetime.desc()).limit(100))]


@router.patch("/trips/{trip_id}/status")
def set_platform_trip_status(trip_id: int, data: OperatorTripStatusRequest, db: Session = Depends(get_db), current_admin: User = Depends(require_admin_permission("PLATFORM_DATA_MANAGE"))):
    trip = db.get(Trip, trip_id)
    if trip is None:
        raise HTTPException(404, "Trip not found")
    if trip.status in {"COMPLETED", "CANCELLED"}:
        raise HTTPException(409, f"A {trip.status.lower()} trip cannot be changed")
    trip.status = data.status
    db.commit(); db.refresh(trip)
    return {"id": trip.id, "status": trip.status}


@router.get("/bookings")
def list_platform_bookings(db: Session = Depends(get_db), current_admin: User = Depends(require_admin_permission("PLATFORM_BOOKING_VIEW"))):
    return [{"id": x.id, "booking_reference": x.booking_reference, "customer_id": x.customer_id,
             "trip_id": x.trip_id, "status": x.status, "total_fare": x.total_fare,
             "created_at": x.created_at}
            for x in db.scalars(select(Booking).order_by(Booking.created_at.desc()).limit(100))]


@router.get("/payments")
def list_platform_payments(db: Session = Depends(get_db), current_admin: User = Depends(require_admin_permission("PLATFORM_PAYMENT_VIEW"))):
    return [{"id": x.id, "booking_id": x.booking_id, "amount": x.amount,
             "currency": x.currency, "status": x.status, "completed_at": x.completed_at}
            for x in db.scalars(select(Payment).order_by(Payment.id.desc()).limit(100))]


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
