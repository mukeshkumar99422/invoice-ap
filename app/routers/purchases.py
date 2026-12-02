from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import PurchaseOrder
from ..schemas import PurchaseIn
from ..services import purchases as svc

router = APIRouter(prefix="/api/purchases", tags=["purchases"])


def _out(p: PurchaseOrder) -> dict:
    return {"order_id": p.order_id, "vendor_name": p.vendor_name, "order_date": p.order_date.isoformat(),
            "product": p.product, "total_amount": float(p.total_amount),
            "tax": None if p.tax is None else float(p.tax), "source": p.source}


@router.get("")
def list_purchases(db: Session = Depends(get_db)):
    rows = db.scalars(select(PurchaseOrder).order_by(PurchaseOrder.order_date.desc(), PurchaseOrder.id.desc()).limit(300))
    return [_out(p) for p in rows]


@router.post("")
def add_purchase(body: PurchaseIn, db: Session = Depends(get_db)):
    if db.scalar(select(PurchaseOrder.id).where(PurchaseOrder.order_id == body.order_id.strip())):
        raise HTTPException(409, f"Order {body.order_id} already exists")
    p = PurchaseOrder(**body.model_dump(), source="manual")
    p.order_id = p.order_id.strip()
    db.add(p)
    db.commit()
    return _out(p)


@router.post("/upload")
async def upload_purchases(file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = await file.read()
    try:
        return svc.upsert_from_file(db, file.filename or "upload.csv", content)
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.delete("/{order_id}")
def delete_purchase(order_id: str, db: Session = Depends(get_db)):
    p = db.scalar(select(PurchaseOrder).where(PurchaseOrder.order_id == order_id))
    if not p:
        raise HTTPException(404, "Not found")
    db.delete(p)
    db.commit()
    return {"ok": True}
