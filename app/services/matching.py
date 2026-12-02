"""Invoice <-> purchase-order matching.

Division of labour:
  * LLM  -> fuzzy judgement (which PO? same vendor? same product? partial billing?)
  * code -> everything numeric/deterministic (amount & tax deltas, tolerance, duplicates, level)
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field
from rapidfuzz import fuzz
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..llm import get_llm
from ..models import ApprovedInvoice, PurchaseOrder
from ..prompts import MATCH_SYSTEM

LEGAL = {"inc", "llc", "ltd", "limited", "pvt", "private", "corp", "corporation", "co", "company", "llp", "plc", "gmbh"}
CENT = Decimal("0.01")
LEVEL_LABELS = {1: "Matched", 2: "Minor differences", 3: "Significant differences"}


class MatchJudgement(BaseModel):
    matched_order_id: Optional[str] = Field(None, description="order_id of best candidate or null")
    vendor_same: bool
    product_equivalent: bool
    split_invoice_suspected: bool
    confidence: float = Field(ge=0, le=1)
    reasoning: str


def _norm_vendor(s: str | None) -> str:
    words = re.sub(r"[^a-z0-9 ]", " ", (s or "").lower()).split()
    return " ".join(w for w in words if w not in LEGAL)


def _d(v) -> Decimal | None:
    return None if v is None else Decimal(str(v))


def _pct(delta: Decimal, base: Decimal) -> float:
    if base == 0:
        return 0.0 if delta == 0 else 100.0
    return float(abs(delta) / abs(base) * 100)


def _money(v: Decimal | None) -> float | None:
    return None if v is None else float(v)


def get_candidates(db: Session, inv: dict) -> list[PurchaseOrder]:
    """Only the latest `match_window_days` of purchase data, ranked by similarity, capped."""
    since = date.today() - timedelta(days=settings.match_window_days)
    pos = list(db.scalars(select(PurchaseOrder).where(PurchaseOrder.order_date >= since)))
    vendor, total = _norm_vendor(inv.get("vendor_name")), inv.get("total_amount")

    def score(po: PurchaseOrder) -> float:
        s = fuzz.token_set_ratio(vendor, _norm_vendor(po.vendor_name)) if vendor else 0
        a = max(0.0, 100 - abs(float(po.total_amount) - total) / total * 100) if total else 0
        return s + a

    pos.sort(key=score, reverse=True)
    return pos[: settings.max_candidates]


def _already_invoiced(db: Session, order_ids: list[str]) -> dict[str, Decimal]:
    if not order_ids:
        return {}
    rows = db.execute(
        select(ApprovedInvoice.order_id, func.sum(ApprovedInvoice.total_amount))
        .where(ApprovedInvoice.order_id.in_(order_ids))
        .group_by(ApprovedInvoice.order_id)
    ).all()
    return {oid: Decimal(s) for oid, s in rows}


def _is_duplicate(db: Session, inv: dict) -> bool:
    number, vendor = (inv.get("invoice_number") or "").strip().lower(), _norm_vendor(inv.get("vendor_name"))
    if not number:
        return False
    rows = db.execute(
        select(ApprovedInvoice.vendor_name).where(func.lower(ApprovedInvoice.invoice_number) == number)
    ).all()
    return any(_norm_vendor(v) == vendor or fuzz.ratio(_norm_vendor(v), vendor) >= 90 for (v,) in rows)


def _judge(inv: dict, cands: list[PurchaseOrder], invoiced: dict[str, Decimal]) -> MatchJudgement:
    payload = {
        "invoice": {k: inv.get(k) for k in
                    ("invoice_number", "vendor_name", "invoice_date", "product", "total_amount", "tax", "po_reference")},
        "candidate_purchase_orders": [{
            "order_id": p.order_id, "vendor_name": p.vendor_name, "order_date": p.order_date.isoformat(),
            "product": p.product, "total_amount": float(p.total_amount),
            "tax": _money(p.tax), "already_invoiced": _money(invoiced.get(p.order_id, Decimal(0))),
        } for p in cands],
    }
    msg = "<data>\n" + json.dumps(payload, indent=1, default=str) + "\n</data>"
    return get_llm().with_structured_output(MatchJudgement).invoke(
        [SystemMessage(MATCH_SYSTEM), HumanMessage(msg)]
    )


def run_matching(db: Session, inv: dict) -> dict:
    cands = get_candidates(db, inv)
    vendor_record = {
        "invoice_number": inv.get("invoice_number"), "vendor_name": inv.get("vendor_name"),
        "date": inv.get("invoice_date"), "product": inv.get("product"),
        "total_amount": inv.get("total_amount"), "tax": inv.get("tax"),
    }
    duplicate = _is_duplicate(db, inv)
    issues: list[str] = []
    if duplicate:
        issues.append("An invoice with the same number from this vendor was already approved (possible duplicate).")
    if not (inv.get("invoice_number") or "").strip():
        issues.append("Invoice number is missing.")

    invoiced = _already_invoiced(db, [p.order_id for p in cands])
    judgement = _judge(inv, cands, invoiced) if cands else None
    po = next((p for p in cands if judgement and p.order_id == judgement.matched_order_id), None)

    if po is None:
        issues.insert(0, f"No matching purchase order found among {len(cands)} order(s) from the last "
                         f"{settings.match_window_days} days.")
        return {
            "level": 3, "level_label": LEVEL_LABELS[3], "matched": False, "order_id": None,
            "own_record": None, "vendor_record": vendor_record, "checks": {}, "issues": issues,
            "reasoning": judgement.reasoning if judgement else "No purchase orders in the comparison window.",
            "confidence": judgement.confidence if judgement else 0, "duplicate": duplicate,
            "candidates_considered": len(cands),
        }

    level, checks = 1, {}

    def check(field: str, status: str, detail: str, bump: int = 1):
        nonlocal level
        checks[field] = {"status": status, "detail": detail}
        level = max(level, bump)

    # vendor
    if _norm_vendor(inv.get("vendor_name")) == _norm_vendor(po.vendor_name):
        check("vendor_name", "match", "Same vendor")
    elif judgement.vendor_same:
        check("vendor_name", "minor", "Vendor name differs slightly (spelling/abbreviation)", 2)
        issues.append(f"Vendor name differs: '{po.vendor_name}' vs '{inv.get('vendor_name')}'.")
    else:
        check("vendor_name", "major", "Different vendor", 3)
        issues.append(f"Vendor mismatch: '{po.vendor_name}' vs '{inv.get('vendor_name')}'.")

    # product
    if not inv.get("product"):
        check("product", "minor", "Product missing on invoice", 2)
        issues.append("Product/description missing on the invoice.")
    elif judgement.product_equivalent:
        check("product", "match", "Equivalent goods/services")
    else:
        check("product", "major", "Goods/services differ", 3)
        issues.append(f"Product differs: ours '{po.product}' vs invoice '{inv.get('product')}'.")

    # total (against remaining balance when the order was already part-invoiced)
    inv_total, po_total = _d(inv.get("total_amount")), po.total_amount
    already = invoiced.get(po.order_id, Decimal(0))
    base_total = po_total - already if already > 0 else po_total
    partial = False
    if inv_total is None:
        check("total_amount", "major", "Total missing on invoice", 3)
        issues.append("Invoice total is missing.")
    else:
        delta = inv_total - base_total
        pct = _pct(delta, base_total)
        basis = "remaining balance" if already > 0 else "order total"
        if abs(delta) <= CENT:
            check("total_amount", "match", f"Equals {basis}")
        elif already == 0 and judgement.split_invoice_suspected and CENT < inv_total < po_total:
            partial = True
            check("total_amount", "minor", f"Partial invoice: {inv_total} of {po_total} ordered", 2)
            issues.append(f"Looks like a partial/split invoice ({inv_total} of {po_total}); "
                          f"remaining after this: {po_total - inv_total}.")
        elif pct <= settings.amount_tolerance_pct:
            check("total_amount", "minor", f"Differs by {delta:+} ({pct:.2f}%) from {basis}, within tolerance", 2)
            issues.append(f"Total differs by {delta:+} ({pct:.2f}%): {basis} {base_total} vs invoice {inv_total}.")
        else:
            check("total_amount", "major", f"Differs by {delta:+} ({pct:.2f}%) from {basis}", 3)
            issues.append(f"Total differs by {delta:+} ({pct:.2f}%): {basis} {base_total} vs invoice {inv_total}.")

    # tax (only when both sides know it, and not for partial invoices)
    inv_tax, po_tax = _d(inv.get("tax")), po.tax
    if partial or inv_tax is None or po_tax is None:
        check("tax", "skip", "Not compared (partial invoice or tax unknown on one side)")
    else:
        t_delta = inv_tax - po_tax
        t_pct = _pct(t_delta, po_tax)
        if abs(t_delta) <= CENT:
            check("tax", "match", "Same tax")
        elif t_pct <= settings.amount_tolerance_pct or abs(t_delta) <= Decimal("1.00"):
            check("tax", "minor", f"Differs by {t_delta:+}, within tolerance", 2)
            issues.append(f"Tax differs by {t_delta:+}: ours {po_tax} vs invoice {inv_tax}.")
        else:
            check("tax", "major", f"Differs by {t_delta:+} ({t_pct:.2f}%)", 3)
            issues.append(f"Tax differs by {t_delta:+} ({t_pct:.2f}%): ours {po_tax} vs invoice {inv_tax}.")

    # date
    inv_date = date.fromisoformat(inv["invoice_date"]) if inv.get("invoice_date") else None
    if inv_date is None:
        check("date", "minor", "Invoice date missing", 2)
        issues.append("Invoice date is missing.")
    elif inv_date < po.order_date:
        check("date", "minor", "Invoice is dated before the order", 2)
        issues.append(f"Invoice date {inv_date} is before the order date {po.order_date}.")
    else:
        check("date", "match", f"{(inv_date - po.order_date).days} day(s) after order")

    if duplicate:
        level = 3
    if not (inv.get("invoice_number") or "").strip():
        level = 3

    return {
        "level": level, "level_label": LEVEL_LABELS[level], "matched": True, "order_id": po.order_id,
        "own_record": {
            "order_id": po.order_id, "vendor_name": po.vendor_name, "date": po.order_date.isoformat(),
            "product": po.product, "total_amount": _money(po.total_amount), "tax": _money(po.tax),
            "already_invoiced": _money(already),
        },
        "vendor_record": vendor_record, "checks": checks, "issues": issues,
        "reasoning": judgement.reasoning, "confidence": judgement.confidence,
        "duplicate": duplicate, "candidates_considered": len(cands),
    }
