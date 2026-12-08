
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core.permissions import require_operator_permission
from app.schemas.stops import (
    StopResponse,
    OperatorStopRequest,
    OperatorStopResponse,
)
from app.services.stop_service import (
    list_approved_stops,
    request_operator_stop,
    list_operator_stop_requests,
)

router = APIRouter(prefix="/stops", tags=["Stop Management"])


def handle_stop_error(exc: ValueError):
    message = str(exc)

    if "not found" in message.lower():
        code = status.HTTP_404_NOT_FOUND
    elif "already" in message.lower():
        code = status.HTTP_409_CONFLICT
    else:
        code = status.HTTP_400_BAD_REQUEST

    raise HTTPException(status_code=code, detail=message)


@router.get("/approved", response_model=list[StopResponse])
def get_approved_platform_stops(
    access=Depends(require_operator_permission("STOP_VIEW")),
    db: Session = Depends(get_db),
):
    return list_approved_stops(db)


@router.post(
    "/requests",
    response_model=OperatorStopResponse,
    status_code=201,
)
def request_stop_access(
    data: OperatorStopRequest,
    access=Depends(require_operator_permission("STOP_REQUEST")),
    db: Session = Depends(get_db),
):
    try:
        return request_operator_stop(
            db,
            access["operator_id"],
            data.stop_id,
        )
    except ValueError as exc:
        handle_stop_error(exc)


@router.get(
    "/requests",
    response_model=list[OperatorStopResponse],
)
def get_my_stop_requests(
    access=Depends(require_operator_permission("STOP_VIEW")),
    db: Session = Depends(get_db),
):
    return list_operator_stop_requests(
        db,
        operator_id=access["operator_id"],
    )
