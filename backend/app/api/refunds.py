from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.admin import require_admin_permission
from app.db.session import get_db
from app.models.user import User
from app.models.refund import Refund
from app.models.payment import Payment

router = APIRouter(prefix="/admin/refunds", tags=["Admin Refunds"])


@router.get("")
def list_simulated_refunds(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin_permission("REFUND_VIEW")),
):
    refunds = db.query(Refund).order_by(Refund.created_at.desc()).limit(100).all()
    return [{"id": item.id, "payment_id": item.payment_id, "amount": item.amount,
             "currency": item.currency, "status": item.status, "reason": item.reason,
             "created_at": item.created_at} for item in refunds]


@router.post("/{refund_id}/process")
def process_simulated_refund(
    refund_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin_permission("REFUND_PROCESS")),
):
    try:
        refund = (
            db.query(Refund)
            .filter(Refund.id == refund_id)
            .with_for_update()
            .first()
        )

        if not refund:
            raise HTTPException(404, "Refund not found")

        if refund.status != "PENDING":
            raise HTTPException(
                409,
                "Only pending refunds can be processed",
            )

        payment = (
            db.query(Payment)
            .filter(Payment.id == refund.payment_id)
            .with_for_update()
            .first()
        )

        if not payment:
            raise HTTPException(404, "Payment not found")

        if payment.status not in ("SUCCESS", "PARTIALLY_REFUNDED"):
            raise HTTPException(
                409,
                "Payment is not eligible for refund processing",
            )

        # Include pending and processed refunds in the reserved total.
        refunds = (
            db.query(Refund)
            .filter(
                Refund.payment_id == payment.id,
                Refund.status.in_(["PENDING", "PROCESSED"]),
            )
            .all()
        )

        reserved_total = sum(
            (Decimal(str(item.amount)) for item in refunds),
            Decimal("0.00"),
        )

        if reserved_total > Decimal(str(payment.amount)):
            raise HTTPException(
                409,
                "Total refunds exceed the original payment",
            )

        # Simulate successful refund processing.
        refund.status = "PROCESSED"
        refund.processed_at = datetime.utcnow()

        db.flush()

        processed_refunds = (
            db.query(Refund)
            .filter(
                Refund.payment_id == payment.id,
                Refund.status == "PROCESSED",
            )
            .all()
        )

        processed_total = sum(
            (Decimal(str(item.amount)) for item in processed_refunds),
            Decimal("0.00"),
        )

        if processed_total >= Decimal(str(payment.amount)):
            payment.status = "REFUNDED"
        elif processed_total > 0:
            payment.status = "PARTIALLY_REFUNDED"

        db.commit()
        db.refresh(refund)
        db.refresh(payment)

        return {
            "message": "Simulated refund processed successfully",
            "refund_id": refund.id,
            "refund_amount": str(refund.amount),
            "refund_status": refund.status,
            "payment_id": payment.id,
            "payment_status": payment.status,
            "processed_at": refund.processed_at,
            "processed_by_admin": current_admin.id,
            "is_simulated": True,
        }

    except Exception:
        db.rollback()
        raise
