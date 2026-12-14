
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core.permissions import require_operator_permission
from app.schemas.routes import (
    RouteCreateRequest,
    RouteUpdateRequest,
    RouteStatusRequest,
    RouteResponse,
    RouteStopCreateRequest,
    RouteStopUpdateRequest,
    RouteStopResponse,
    RouteFareCreateRequest,
    RouteFareResponse,
)
from app.services.route_service import (
    create_route,
    list_routes,
    get_route,
    update_route,
    update_route_status,
    list_route_stops,
    add_route_stop,
    update_route_stop,
    create_route_fare,
    list_route_fares,
    update_route_fare,
)

router = APIRouter(prefix="/routes", tags=["Route Management"])


def handle_service_error(exc: ValueError):
    message = str(exc)

    if "not found" in message.lower():
        code = status.HTTP_404_NOT_FOUND
    elif "already" in message.lower() or "occupied" in message.lower():
        code = status.HTTP_409_CONFLICT
    else:
        code = status.HTTP_400_BAD_REQUEST

    raise HTTPException(status_code=code, detail=message)


@router.post("", response_model=RouteResponse, status_code=201)
def create_operator_route(
    data: RouteCreateRequest,
    access=Depends(require_operator_permission("ROUTE_CREATE")),
    db: Session = Depends(get_db),
):
    return create_route(db, access["operator_id"], data)


@router.get("", response_model=list[RouteResponse])
def get_operator_routes(
    access=Depends(require_operator_permission("ROUTE_VIEW")),
    db: Session = Depends(get_db),
):
    return list_routes(db, access["operator_id"])


@router.get("/{route_id}", response_model=RouteResponse)
def get_operator_route(
    route_id: int,
    access=Depends(require_operator_permission("ROUTE_VIEW")),
    db: Session = Depends(get_db),
):
    try:
        return get_route(db, access["operator_id"], route_id)
    except ValueError as exc:
        handle_service_error(exc)


@router.patch("/{route_id}", response_model=RouteResponse)
def edit_operator_route(
    route_id: int,
    data: RouteUpdateRequest,
    access=Depends(require_operator_permission("ROUTE_UPDATE")),
    db: Session = Depends(get_db),
):
    try:
        route = get_route(db, access["operator_id"], route_id)
        return update_route(db, route, data.model_dump(exclude_unset=True))
    except ValueError as exc:
        handle_service_error(exc)


@router.patch("/{route_id}/status", response_model=RouteResponse)
def change_route_status(
    route_id: int,
    data: RouteStatusRequest,
    access=Depends(require_operator_permission("ROUTE_STATUS_UPDATE")),
    db: Session = Depends(get_db),
):
    try:
        route = get_route(db, access["operator_id"], route_id)
        return update_route_status(db, route, data.status)
    except ValueError as exc:
        handle_service_error(exc)


@router.get("/{route_id}/stops", response_model=list[RouteStopResponse])
def get_stops_for_route(
    route_id: int,
    access=Depends(require_operator_permission("ROUTE_VIEW")),
    db: Session = Depends(get_db),
):
    try:
        get_route(db, access["operator_id"], route_id)
        return list_route_stops(db, route_id)
    except ValueError as exc:
        handle_service_error(exc)


@router.post(
    "/{route_id}/stops",
    response_model=RouteStopResponse,
    status_code=201,
)
def add_stop_to_route(
    route_id: int,
    data: RouteStopCreateRequest,
    access=Depends(require_operator_permission("ROUTE_STOP_MANAGE")),
    db: Session = Depends(get_db),
):
    try:
        return add_route_stop(db, access["operator_id"], route_id, data)
    except ValueError as exc:
        handle_service_error(exc)


@router.patch(
    "/{route_id}/stops/{route_stop_id}",
    response_model=RouteStopResponse,
)
def edit_route_stop(
    route_id: int,
    route_stop_id: int,
    data: RouteStopUpdateRequest,
    access=Depends(require_operator_permission("ROUTE_STOP_MANAGE")),
    db: Session = Depends(get_db),
):
    try:
        return update_route_stop(
            db,
            access["operator_id"],
            route_id,
            route_stop_id,
            data.model_dump(exclude_unset=True),
        )
    except ValueError as exc:
        handle_service_error(exc)


@router.get("/{route_id}/fares", response_model=list[RouteFareResponse])
def get_route_fare_matrix(
    route_id: int,
    access=Depends(require_operator_permission("ROUTE_VIEW")),
    db: Session = Depends(get_db),
):
    try:
        return list_route_fares(db, access["operator_id"], route_id)
    except ValueError as exc:
        handle_service_error(exc)


@router.post(
    "/{route_id}/fares",
    response_model=RouteFareResponse,
    status_code=201,
)
def add_route_fare(
    route_id: int,
    data: RouteFareCreateRequest,
    access=Depends(require_operator_permission("ROUTE_FARE_MANAGE")),
    db: Session = Depends(get_db),
):
    try:
        return create_route_fare(db, access["operator_id"], route_id, data)
    except ValueError as exc:
        handle_service_error(exc)


@router.put("/{route_id}/fares/{fare_id}", response_model=RouteFareResponse)
def edit_route_fare(
    route_id: int,
    fare_id: int,
    data: RouteFareCreateRequest,
    access=Depends(require_operator_permission("ROUTE_FARE_MANAGE")),
    db: Session = Depends(get_db),
):
    try:
        return update_route_fare(db, access["operator_id"], route_id, fare_id, data)
    except ValueError as exc:
        handle_service_error(exc)
