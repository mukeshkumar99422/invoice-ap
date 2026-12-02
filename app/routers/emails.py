from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import PendingInvoice
from ..services import gmail

router = APIRouter(prefix="/api/emails", tags=["emails"])


@router.get("")
def list_pending(db: Session = Depends(get_db)):
    rows = db.scalars(
        select(PendingInvoice).where(PendingInvoice.status != "done").order_by(PendingInvoice.received_at.desc())
    )
    return [{
        "id": r.id, "sender_name": r.sender_name, "sender_email": r.sender_email, "subject": r.subject,
        "received_at": r.received_at.isoformat(), "filename": r.filename, "status": r.status,
        "level": (r.match_result or {}).get("level"),
    } for r in rows]


@router.post("/refetch")
def refetch(db: Session = Depends(get_db)):
    try:
        return {"added": gmail.fetch_new_invoices(db)}
    except gmail.GmailNotAuthorized as e:
        raise HTTPException(400, str(e))