from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core.permissions import require_operator_permission
from app.schemas.bus import (
    BusCreateRequest,
    BusUpdateRequest,
    BusStatusRequest,
    BusResponse,
)
from app.services.bus_service import (
    create_bus,
    list_buses,
    get_bus,
    update_bus,
    update_bus_status,
)


router = APIRouter(
    prefix="/buses",
    tags=["Bus Management"],
)


def find_operator_bus(db: Session, operator_id: int, bus_id: int):
    bus = get_bus(db, operator_id, bus_id)

    if bus is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bus not found",
        )

    return bus


# CREATE BUS

@router.post(
    "",
    response_model=BusResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_new_bus(
    data: BusCreateRequest,
    access: dict = Depends(
        require_operator_permission("BUS_CREATE")
    ),
    db: Session = Depends(get_db),
):
    try:
        return create_bus(db, access["operator_id"], data)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )


# LIST OPERATOR BUSES

@router.get(
    "",
    response_model=list[BusResponse],
)
def get_all_operator_buses(
    access: dict = Depends(
        require_operator_permission("BUS_VIEW")
    ),
    db: Session = Depends(get_db),
):
    return list_buses(db, access["operator_id"])


# GET ONE BUS

@router.get(
    "/{bus_id}",
    response_model=BusResponse,
)
def get_one_bus(
    bus_id: int,
    access: dict = Depends(
        require_operator_permission("BUS_VIEW")
    ),
    db: Session = Depends(get_db),
):
    return find_operator_bus(db, access["operator_id"], bus_id)


# UPDATE BUS DETAILS

@router.patch(
    "/{bus_id}",
    response_model=BusResponse,
)
def edit_bus(
    bus_id: int,
    data: BusUpdateRequest,
    access: dict = Depends(
        require_operator_permission("BUS_UPDATE")
    ),
    db: Session = Depends(get_db),
):
    bus = find_operator_bus(db, access["operator_id"], bus_id)

    if bus.status == "SUSPENDED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Suspended buses cannot be edited",
        )

    changes = data.model_dump(exclude_unset=True)

    if not changes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields provided for update",
        )

    try:
        return update_bus(db, bus, changes)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )


# ACTIVATE / DEACTIVATE BUS

@router.patch(
    "/{bus_id}/status",
    response_model=BusResponse,
)
def change_bus_status(
    bus_id: int,
    data: BusStatusRequest,
    access: dict = Depends(
        require_operator_permission("BUS_STATUS_UPDATE")
    ),
    db: Session = Depends(get_db),
):
    bus = find_operator_bus(db, access["operator_id"], bus_id)

    if bus.status == "SUSPENDED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A suspended bus cannot be activated or deactivated by an operator",
        )

    return update_bus_status(db, bus, data.status)