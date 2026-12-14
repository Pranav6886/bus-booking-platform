from datetime import datetime
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.permissions import require_operator_permission
from app.core.security import hash_password
from app.db.session import get_db
from app.models.amenity import Amenity, bus_amenities
from app.models.bus import Bus
from app.models.cancellation_policy_slab import CancellationPolicySlab
from app.models.operator import Operator
from app.models.operator_cancellation_policy import OperatorCancellationPolicy
from app.models.operator_document import OperatorDocument
from app.models.operator_settings import OperatorSettings
from app.models.operator_staff import OperatorStaff
from app.models.role import Permission, Role, role_permissions
from app.models.user import User
from app.schemas.operator_management import (
    BusAmenitiesRequest,
    CancellationPolicyRequest,
    OperatorSettingsRequest,
    StaffCreateRequest,
    StaffStatusRequest,
)


router = APIRouter(prefix="/operator", tags=["Operator Workspace"])
DOCUMENT_DIR = Path(settings.DOCUMENT_STORAGE_DIR)
DOCUMENT_TYPES = {
    "application/pdf": ".pdf",
    "image/jpeg": ".jpg",
    "image/png": ".png",
}
MAX_DOCUMENT_BYTES = 10 * 1024 * 1024


def _get_operator(db: Session, access: dict, owner_only: bool = False):
    operator = db.get(Operator, access["operator_id"])
    if operator is None:
        raise HTTPException(404, "Operator not found")
    if owner_only and operator.primary_owner_id != access["user"].id:
        raise HTTPException(403, "Only the operator account owner can manage this feature")
    return operator


@router.get("/staff")
def list_staff(
    access: dict = Depends(require_operator_permission("OPERATOR_STAFF_MANAGE")),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(OperatorStaff, User, Role)
        .join(User, User.id == OperatorStaff.user_id)
        .join(Role, Role.id == OperatorStaff.role_id)
        .where(OperatorStaff.operator_id == access["operator_id"])
        .order_by(OperatorStaff.id.desc())
    ).all()
    return [{
        "id": staff.id, "user_id": user.id, "first_name": user.first_name,
        "last_name": user.last_name, "email": user.email, "role": role.role_name,
        "status": staff.status, "created_at": staff.created_at,
    } for staff, user, role in rows]


@router.get("/permissions")
def get_operator_permissions(
    access: dict = Depends(require_operator_permission("DASHBOARD_VIEW")),
    db: Session = Depends(get_db),
):
    return list(db.scalars(
        select(Permission.permission_name)
        .join(role_permissions, role_permissions.c.permission_id == Permission.id)
        .where(
            role_permissions.c.role_id == access["role_id"],
            role_permissions.c.scope == "OPERATOR",
            Permission.scope == "OPERATOR",
            Permission.status == "ACTIVE",
        ).order_by(Permission.permission_name)
    ))


@router.post("/staff", status_code=201)
def create_staff(
    data: StaffCreateRequest,
    access: dict = Depends(require_operator_permission("OPERATOR_STAFF_MANAGE")),
    db: Session = Depends(get_db),
):
    _get_operator(db, access)
    role = db.scalar(select(Role).where(
        Role.role_name == data.role, Role.scope == "OPERATOR", Role.status == "ACTIVE",
    ))
    if role is None:
        raise HTTPException(400, "Staff role is not initialized; run the latest migration")
    email = str(data.email).strip().lower()
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise HTTPException(409, "Email is already in use")
    user = User(
        first_name=data.first_name.strip(), last_name=data.last_name.strip(), email=email,
        password_hash=hash_password(data.password), account_type="OPERATOR", status="ACTIVE",
    )
    try:
        db.add(user)
        db.flush()
        staff = OperatorStaff(
            operator_id=access["operator_id"], user_id=user.id, role_id=role.id,
            account_type="OPERATOR", scope="OPERATOR", status="ACTIVE",
        )
        db.add(staff)
        db.commit()
        db.refresh(staff)
        return {"id": staff.id, "email": user.email, "role": role.role_name, "status": staff.status}
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A staff account with this email already exists")


@router.patch("/staff/{staff_id}/status")
def update_staff_status(
    staff_id: int,
    data: StaffStatusRequest,
    access: dict = Depends(require_operator_permission("OPERATOR_STAFF_MANAGE")),
    db: Session = Depends(get_db),
):
    _get_operator(db, access)
    staff = db.scalar(select(OperatorStaff).where(
        OperatorStaff.id == staff_id, OperatorStaff.operator_id == access["operator_id"],
    ))
    if staff is None:
        raise HTTPException(404, "Staff member not found")
    staff.status = data.status
    db.commit()
    return {"id": staff.id, "status": staff.status}


@router.get("/amenities")
def list_amenities(
    access: dict = Depends(require_operator_permission("BUS_VIEW")),
    db: Session = Depends(get_db),
):
    return db.scalars(select(Amenity).where(Amenity.status == "ACTIVE").order_by(Amenity.amenity_name)).all()


@router.get("/buses/{bus_id}/amenities")
def get_bus_amenities(
    bus_id: int,
    access: dict = Depends(require_operator_permission("BUS_VIEW")),
    db: Session = Depends(get_db),
):
    bus = db.scalar(select(Bus).where(Bus.id == bus_id, Bus.operator_id == access["operator_id"]))
    if bus is None:
        raise HTTPException(404, "Bus not found")
    return [{"id": amenity.id, "amenity_name": amenity.amenity_name} for amenity in bus.amenities]


@router.put("/buses/{bus_id}/amenities")
def set_bus_amenities(
    bus_id: int,
    data: BusAmenitiesRequest,
    access: dict = Depends(require_operator_permission("OPERATOR_AMENITY_MANAGE")),
    db: Session = Depends(get_db),
):
    bus = db.scalar(select(Bus).where(Bus.id == bus_id, Bus.operator_id == access["operator_id"]))
    if bus is None:
        raise HTTPException(404, "Bus not found")
    ids = list(dict.fromkeys(data.amenity_ids))
    amenities = list(db.scalars(select(Amenity).where(Amenity.id.in_(ids), Amenity.status == "ACTIVE"))) if ids else []
    if len(amenities) != len(ids):
        raise HTTPException(400, "One or more amenities are unavailable")
    bus.amenities = amenities
    db.commit()
    return [{"id": item.id, "amenity_name": item.amenity_name} for item in amenities]


@router.get("/settings")
def get_operator_settings(
    access: dict = Depends(require_operator_permission("DASHBOARD_VIEW")),
    db: Session = Depends(get_db),
):
    item = db.scalar(select(OperatorSettings).where(OperatorSettings.operator_id == access["operator_id"]))
    return {"turnaround_buffer_minutes": item.turnaround_buffer_minutes if item else 60}


@router.put("/settings")
def set_operator_settings(
    data: OperatorSettingsRequest,
    access: dict = Depends(require_operator_permission("OPERATOR_SETTINGS_MANAGE")),
    db: Session = Depends(get_db),
):
    item = db.scalar(select(OperatorSettings).where(OperatorSettings.operator_id == access["operator_id"]))
    if item is None:
        item = OperatorSettings(operator_id=access["operator_id"], turnaround_buffer_minutes=data.turnaround_buffer_minutes)
        db.add(item)
    else:
        item.turnaround_buffer_minutes = data.turnaround_buffer_minutes
    db.commit()
    return {"turnaround_buffer_minutes": item.turnaround_buffer_minutes}


@router.get("/cancellation-policy")
def get_cancellation_policy(
    access: dict = Depends(require_operator_permission("DASHBOARD_VIEW")),
    db: Session = Depends(get_db),
):
    policy = db.scalar(select(OperatorCancellationPolicy).where(
        OperatorCancellationPolicy.operator_id == access["operator_id"],
        OperatorCancellationPolicy.status == "ACTIVE",
    ).order_by(OperatorCancellationPolicy.id.desc()))
    if policy is None:
        return None
    slabs = db.scalars(select(CancellationPolicySlab).where(
        CancellationPolicySlab.policy_id == policy.id,
    ).order_by(CancellationPolicySlab.min_hours_before_departure)).all()
    return {"policy_name": policy.policy_name, "slabs": [{
        "min_hours_before_departure": slab.min_hours_before_departure,
        "max_hours_before_departure": slab.max_hours_before_departure,
        "charge_percentage": slab.charge_percentage,
        "fixed_charge": slab.fixed_charge,
    } for slab in slabs]}


@router.put("/cancellation-policy")
def set_cancellation_policy(
    data: CancellationPolicyRequest,
    access: dict = Depends(require_operator_permission("OPERATOR_POLICY_MANAGE")),
    db: Session = Depends(get_db),
):
    operator_id = access["operator_id"]
    policy = db.scalar(select(OperatorCancellationPolicy).where(
        OperatorCancellationPolicy.operator_id == operator_id,
        OperatorCancellationPolicy.status == "ACTIVE",
    ).order_by(OperatorCancellationPolicy.id.desc()))
    if policy is None:
        policy = OperatorCancellationPolicy(operator_id=operator_id, policy_name=data.policy_name, status="ACTIVE")
        db.add(policy)
        db.flush()
    else:
        policy.policy_name = data.policy_name
        db.query(CancellationPolicySlab).filter(CancellationPolicySlab.policy_id == policy.id).delete(synchronize_session=False)
    db.add_all([CancellationPolicySlab(policy_id=policy.id, **slab.model_dump()) for slab in data.slabs])
    db.commit()
    return {"policy_name": policy.policy_name, "slabs": len(data.slabs)}


@router.get("/documents")
def list_operator_documents(
    access: dict = Depends(require_operator_permission("OPERATOR_DOCUMENT_MANAGE")),
    db: Session = Depends(get_db),
):
    return [{"id": item.id, "document_type": item.document_type, "verification_status": item.verification_status,
             "uploaded_at": item.uploaded_at, "rejection_reason": item.rejection_reason}
            for item in db.scalars(select(OperatorDocument).where(
                OperatorDocument.operator_id == access["operator_id"],
            ).order_by(OperatorDocument.uploaded_at.desc()))]


@router.post("/documents", status_code=201)
async def upload_operator_document(
    document_type: str,
    request: Request,
    access: dict = Depends(require_operator_permission("OPERATOR_DOCUMENT_MANAGE")),
    db: Session = Depends(get_db),
):
    operator = _get_operator(db, access, owner_only=True)
    content_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
    suffix = DOCUMENT_TYPES.get(content_type)
    if suffix is None:
        raise HTTPException(415, "Upload a PDF, JPEG, or PNG document")
    if not document_type.strip() or len(document_type.strip()) > 100:
        raise HTTPException(422, "Document type must be between 1 and 100 characters")
    chunks = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > MAX_DOCUMENT_BYTES:
            raise HTTPException(413, "Document must be 10 MB or smaller")
        chunks.append(chunk)
    content = b"".join(chunks)
    if not content:
        raise HTTPException(400, "Document is empty")
    key = f"operator_documents/{operator.id}/{uuid4().hex}{suffix}"
    path = DOCUMENT_DIR / key
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    try:
        item = OperatorDocument(
            operator_id=operator.id, uploaded_by_user_id=operator.primary_owner_id,
            document_type=document_type.strip(), storage_key=key,
        )
        db.add(item)
        db.commit()
        db.refresh(item)
        return {"id": item.id, "document_type": item.document_type, "verification_status": item.verification_status,
                "uploaded_at": item.uploaded_at}
    except Exception:
        db.rollback()
        path.unlink(missing_ok=True)
        raise


@router.get("/documents/{document_id}/file")
def download_operator_document(
    document_id: int,
    access: dict = Depends(require_operator_permission("OPERATOR_DOCUMENT_MANAGE")),
    db: Session = Depends(get_db),
):
    from fastapi.responses import FileResponse
    item = db.scalar(select(OperatorDocument).where(
        OperatorDocument.id == document_id, OperatorDocument.operator_id == access["operator_id"],
    ))
    if item is None:
        raise HTTPException(404, "Document not found")
    path = (DOCUMENT_DIR / item.storage_key).resolve()
    if DOCUMENT_DIR.resolve() not in path.parents or not path.is_file():
        raise HTTPException(404, "Document file not found")
    suffix = path.suffix.lower()
    media_type = {".pdf": "application/pdf", ".jpg": "image/jpeg", ".png": "image/png"}[suffix]
    return FileResponse(path, media_type=media_type, filename=f"operator-document-{item.id}{suffix}")
