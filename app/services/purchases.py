import io
from datetime import date
from decimal import Decimal, InvalidOperation

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import PurchaseOrder

ALIASES = {
    "po": "order_id", "po_number": "order_id", "po_no": "order_id", "orderid": "order_id",
    "vendor": "vendor_name", "supplier": "vendor_name", "supplier_name": "vendor_name",
    "date": "order_date", "po_date": "order_date",
    "item": "product", "description": "product", "items": "product",
    "amount": "total_amount", "total": "total_amount", "grand_total": "total_amount",
    "tax_amount": "tax", "gst": "tax", "vat": "tax",
}
REQUIRED = ["order_id", "vendor_name", "order_date", "product", "total_amount"]


def _read(filename: str, content: bytes) -> pd.DataFrame:
    if filename.lower().endswith((".xlsx", ".xls")):
        df = pd.read_excel(io.BytesIO(content), dtype=str)
    else:
        df = pd.read_csv(io.BytesIO(content), dtype=str)
    df.columns = [ALIASES.get(c, c) for c in
                  (str(c).strip().lower().replace(" ", "_") for c in df.columns)]
    return df


def _num(v) -> Decimal | None:
    if v is None or (isinstance(v, float) and pd.isna(v)) or str(v).strip() in ("", "nan", "None"):
        return None
    try:
        return Decimal(str(v).replace(",", "").strip())
    except InvalidOperation:
        raise ValueError(f"bad number: {v!r}")


def upsert_from_file(db: Session, filename: str, content: bytes) -> dict:
    df = _read(filename, content)
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required column(s): {', '.join(missing)}. "
                         f"Expected: {', '.join(REQUIRED)}, tax (optional)")
    inserted = updated = 0
    errors: list[str] = []
    for i, row in df.iterrows():
        line = i + 2  # header is line 1
        try:
            order_id = str(row["order_id"]).strip()
            if not order_id or order_id == "nan":
                raise ValueError("order_id empty")
            odate = pd.to_datetime(row["order_date"], errors="coerce")
            if pd.isna(odate):
                raise ValueError(f"bad date: {row['order_date']!r}")
            total = _num(row["total_amount"])
            if total is None:
                raise ValueError("total_amount empty")
            values = dict(
                vendor_name=str(row["vendor_name"]).strip(), order_date=odate.date(),
                product=str(row["product"]).strip(), total_amount=total,
                tax=_num(row["tax"]) if "tax" in df.columns else None, source="upload",
            )
            existing = db.scalar(select(PurchaseOrder).where(PurchaseOrder.order_id == order_id))
            if existing:
                for k, v in values.items():
                    setattr(existing, k, v)
                updated += 1
            else:
                db.add(PurchaseOrder(order_id=order_id, **values))
                inserted += 1
        except Exception as e:  # keep going; report per-row problems
            errors.append(f"Line {line}: {e}")
    db.commit()
    return {"inserted": inserted, "updated": updated, "errors": errors}
