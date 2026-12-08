
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.operator import Operator
from app.models.operator_approval import OperatorApproval


def get_pending_operators(db: Session) -> list[Operator]:
    """Return all operators awaiting administrator review."""

    statement = (
        select(Operator)
        .where(Operator.status == "PENDING")
        .order_by(Operator.created_at.asc())
    )

    return list(db.scalars(statement).all())


def decide_operator(
    db: Session,
    operator_id: int,
    admin_id: int,
    decision: str,
    remarks: str | None = None,
) -> tuple[Operator, OperatorApproval]:
    """Approve, reject, or suspend an operator and record the decision."""

    decision = decision.upper()

    allowed_decisions = {"APPROVED", "REJECTED", "SUSPENDED"}

    if decision not in allowed_decisions:
        raise ValueError("Invalid operator decision")

    if remarks is not None:
        remarks = remarks.strip() or None

    if decision == "REJECTED" and not remarks:
        raise ValueError("A rejection reason is required")

    try:
        # Lock the operator row to prevent concurrent decisions.
        operator = db.scalar(
            select(Operator)
            .where(Operator.id == operator_id)
            .with_for_update()
        )

        if operator is None:
            raise ValueError("Operator not found")

        # Validate the current operator status.
        if decision in {"APPROVED", "REJECTED"}:
            if operator.status != "PENDING":
                raise ValueError(
                    "Only pending operators can be approved or rejected"
                )

        elif decision == "SUSPENDED":
            if operator.status != "APPROVED":
                raise ValueError(
                    "Only approved operators can be suspended"
                )

        # Update operator status.
        operator.status = decision

        # Create an administrator decision history record.
        approval = OperatorApproval(
            operator_id=operator.id,
            admin_id=admin_id,
            admin_account_type="ADMIN",
            decision=decision,
            remarks=remarks,
        )

        db.add(approval)
        db.flush()

        db.commit()

        db.refresh(operator)
        db.refresh(approval)

        return operator, approval

    except Exception:
        db.rollback()
        raise
