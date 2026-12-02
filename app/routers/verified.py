from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import ApprovedInvoice

router = APIRouter(prefix="/api/verified", tags=["verified"])


@router.get("")
def list_verified(db: Session = Depends(get_db)):
    rows = db.scalars(
        select(ApprovedInvoice).order_by(ApprovedInvoice.approved_at.desc(), ApprovedInvoice.id.desc()).limit(1000)
    )
    return [{
        "id": r.id, "order_id": r.order_id, "invoice_number": r.invoice_number, "vendor_name": r.vendor_name,
        "invoice_date": r.invoice_date.isoformat() if r.invoice_date else None, "product": r.product,
        "total_amount": float(r.total_amount), "tax": None if r.tax is None else float(r.tax),
        "match_level": r.match_level, "source_filename": r.source_filename,
        "approved_at": r.approved_at.isoformat(),
    } for r in rows]