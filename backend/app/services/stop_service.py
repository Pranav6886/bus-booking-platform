
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.stop import Stop
from app.models.operator_stop import OperatorStop


def create_central_stop(db: Session, data) -> Stop:
    """Create a central stop awaiting platform-admin approval."""

    if (data.latitude is None) != (data.longitude is None):
        raise ValueError("Latitude and longitude must be provided together")

    existing = db.scalar(
        select(Stop).where(
            Stop.city == data.city,
            Stop.stop_name == data.stop_name,
        )
    )

    if existing:
        raise ValueError("A stop with this name already exists in this city")

    stop = Stop(
        city=data.city,
        stop_name=data.stop_name,
        address=data.address,
        latitude=data.latitude,
        longitude=data.longitude,
        status="PENDING",
    )

    try:
        db.add(stop)
        db.commit()
        db.refresh(stop)
        return stop
    except IntegrityError:
        db.rollback()
        raise ValueError("A stop with this name already exists in this city")


def list_approved_stops(db: Session) -> list[Stop]:
    """List centrally approved stops available for operators to request."""

    statement = (
        select(Stop)
        .where(Stop.status == "APPROVED")
        .order_by(Stop.city, Stop.stop_name)
    )

    return list(db.scalars(statement).all())


def list_pending_stops(db: Session) -> list[Stop]:
    """List central stops awaiting platform-admin approval."""

    statement = (
        select(Stop)
        .where(Stop.status == "PENDING")
        .order_by(Stop.created_at.asc())
    )

    return list(db.scalars(statement).all())


def review_central_stop(
    db: Session,
    stop_id: int,
    decision: str,
) -> Stop:
    """Approve or reject a central stop."""

    if decision not in {"APPROVED", "REJECTED"}:
        raise ValueError("Invalid stop decision")

    stop = db.scalar(
        select(Stop)
        .where(Stop.id == stop_id)
        .with_for_update()
    )

    if stop is None:
        raise ValueError("Stop not found")

    if stop.status != "PENDING":
        raise ValueError("Only pending stops can be reviewed")

    stop.status = decision
    stop.reviewed_at = datetime.utcnow()

    db.commit()
    db.refresh(stop)

    return stop


def request_operator_stop(
    db: Session,
    operator_id: int,
    stop_id: int,
) -> OperatorStop:
    """Request access to an approved central stop."""

    stop = db.scalar(
        select(Stop).where(
            Stop.id == stop_id,
            Stop.status == "APPROVED",
        )
    )

    if stop is None:
        raise ValueError("Approved central stop not found")

    existing = db.scalar(
        select(OperatorStop).where(
            OperatorStop.operator_id == operator_id,
            OperatorStop.stop_id == stop_id,
        )
    )

    if existing:
        raise ValueError("This operator has already requested this stop")

    operator_stop = OperatorStop(
        operator_id=operator_id,
        stop_id=stop_id,
        approval_status="PENDING",
    )

    try:
        db.add(operator_stop)
        db.commit()
        db.refresh(operator_stop)
        return operator_stop
    except IntegrityError:
        db.rollback()
        raise ValueError("This operator has already requested this stop")


def list_operator_stop_requests(
    db: Session,
    operator_id: int | None = None,
) -> list[OperatorStop]:
    """List pending requests, optionally filtered by operator."""

    statement = (
        select(OperatorStop)
        .where(OperatorStop.approval_status == "PENDING")
        .order_by(OperatorStop.created_at.asc())
    )

    if operator_id is not None:
        statement = statement.where(
            OperatorStop.operator_id == operator_id
        )

    return list(db.scalars(statement).all())


def decide_operator_stop(
    db: Session,
    operator_stop_id: int,
    decision: str,
) -> OperatorStop:
    """Approve or reject an operator's stop-access request."""

    if decision not in {"APPROVED", "REJECTED"}:
        raise ValueError("Invalid operator-stop decision")

    operator_stop = db.scalar(
        select(OperatorStop)
        .where(OperatorStop.id == operator_stop_id)
        .with_for_update()
    )

    if operator_stop is None:
        raise ValueError("Operator stop request not found")

    if operator_stop.approval_status != "PENDING":
        raise ValueError("Only pending requests can be reviewed")

    operator_stop.approval_status = decision
    operator_stop.approved_at = (
        datetime.utcnow() if decision == "APPROVED" else None
    )

    db.commit()
    db.refresh(operator_stop)

    return operator_stop
