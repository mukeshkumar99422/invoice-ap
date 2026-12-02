import json
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..llm import get_llm
from ..models import ApprovedInvoice, PendingInvoice, VendorQuery
from ..prompts import DRAFT_HUMAN, DRAFT_SYSTEM
from ..schemas import ExtractedUpdate, VendorEmailIn
from ..services import extraction, gmail, matching, pdf, s3

router = APIRouter(prefix="/api/invoices", tags=["invoices"])

_draft_chain = (
    ChatPromptTemplate.from_messages([("system", DRAFT_SYSTEM), ("human", DRAFT_HUMAN)])
    | get_llm()
    | StrOutputParser()
)


def _get(db: Session, inv_id: int) -> PendingInvoice:
    inv = db.get(PendingInvoice, inv_id)
    if not inv or inv.status == "done":
        raise HTTPException(404, "Invoice not found (or already processed)")
    return inv


def _out(inv: PendingInvoice) -> dict:
    return {
        "id": inv.id, "sender_name": inv.sender_name, "sender_email": inv.sender_email,
        "subject": inv.subject, "received_at": inv.received_at.isoformat(), "filename": inv.filename,
        "status": inv.status, "extracted": inv.extracted, "match_result": inv.match_result,
        "image_urls": [s3.presign(k) for k in (inv.image_keys or [])], "pdf_url": s3.presign(inv.file_key),
    }


def _finish(db: Session, inv: PendingInvoice) -> None:
    """Remove from the pending list and delete the PDF + page images from S3."""
    s3.delete_prefix(inv.s3_prefix)
    inv.status, inv.file_key, inv.image_keys = "done", None, []
    db.commit()


# ---- pipeline steps (shared by the single-invoice endpoints and the bulk endpoint) ----

def _run_extract(db: Session, inv: PendingInvoice) -> None:
    pdf_bytes = s3.download_bytes(inv.file_key)
    if not inv.image_keys:
        keys = []
        for i, png in enumerate(pdf.render_pages(pdf_bytes, settings.max_pages), start=1):
            key = f"{inv.s3_prefix}/page-{i}.png"
            s3.upload_bytes(key, png, "image/png")
            keys.append(key)
        inv.image_keys = keys
    images = [s3.download_bytes(k) for k in inv.image_keys]
    try:
        inv.extracted = extraction.extract_invoice(pdf_bytes, images)
    except Exception as e:
        raise HTTPException(502, f"Extraction failed: {e}")
    inv.status, inv.match_result = "extracted", None
    db.commit()


def _run_analyze(db: Session, inv: PendingInvoice) -> None:
    if not inv.extracted:
        raise HTTPException(400, "Extract the invoice first")
    try:
        inv.match_result = matching.run_matching(db, inv.extracted)
    except Exception as e:
        raise HTTPException(502, f"Matching failed: {e}")
    inv.status = "analyzed"
    db.commit()


def _approve(db: Session, inv: PendingInvoice) -> None:
    result, d = inv.match_result, inv.extracted
    if not result or not result.get("order_id"):
        raise HTTPException(400, "No matched order_id; cannot approve. Write to the vendor instead.")
    if d.get("total_amount") is None or not d.get("vendor_name"):
        raise HTTPException(400, "Vendor name and total amount are required")
    db.add(ApprovedInvoice(
        order_id=result["order_id"], invoice_number=d.get("invoice_number"), vendor_name=d["vendor_name"],
        invoice_date=date.fromisoformat(d["invoice_date"]) if d.get("invoice_date") else None,
        product=d.get("product"), total_amount=d["total_amount"], tax=d.get("tax"),
        match_level=result["level"], source_filename=inv.filename,
    ))
    _finish(db, inv)


# ---- endpoints ----

@router.get("/{inv_id}")
def get_invoice(inv_id: int, db: Session = Depends(get_db)):
    return _out(_get(db, inv_id))


@router.post("/{inv_id}/extract")
def extract(inv_id: int, db: Session = Depends(get_db)):
    inv = _get(db, inv_id)
    _run_extract(db, inv)
    return _out(inv)


@router.put("/{inv_id}/extracted")
def save_extracted(inv_id: int, body: ExtractedUpdate, db: Session = Depends(get_db)):
    inv = _get(db, inv_id)
    data = {**(inv.extracted or {}), **body.model_dump(mode="json")}
    data["missing_fields"] = extraction.compute_missing(data)
    inv.extracted, inv.match_result, inv.status = data, None, "extracted"
    db.commit()
    return _out(inv)


@router.post("/{inv_id}/analyze")
def analyze(inv_id: int, db: Session = Depends(get_db)):
    inv = _get(db, inv_id)
    _run_analyze(db, inv)
    return _out(inv)


@router.post("/{inv_id}/approve")
def approve(inv_id: int, db: Session = Depends(get_db)):
    inv = _get(db, inv_id)
    _approve(db, inv)
    return {"ok": True}


@router.post("/{inv_id}/auto-process")
def auto_process(inv_id: int, db: Session = Depends(get_db)):
    """Hands-free pipeline for one invoice: extract -> analyse -> approve.

    Only a fully valid invoice is approved: all required fields extracted, Level 1, a matched order,
    not a duplicate, and AI confidence >= AUTO_APPROVE_MIN_CONFIDENCE. Anything else is left in the
    pending list (already extracted / analysed) so the reviewer can handle it in the normal flow.
    """
    inv = _get(db, inv_id)

    def result(outcome: str, message: str) -> dict:
        level = (inv.match_result or {}).get("level")
        return {"id": inv_id, "outcome": outcome, "level": level, "message": message}

    if not inv.extracted:
        _run_extract(db, inv)

    missing = extraction.compute_missing(inv.extracted)
    if missing:
        return result("needs_review", "Missing: " + ", ".join(missing))

    _run_analyze(db, inv)
    r = inv.match_result
    if r["level"] != 1 or not r.get("order_id") or r.get("duplicate"):
        issues = r.get("issues") or []
        return result("needs_review", issues[0] if issues else "Differences found")

    confidence = r.get("confidence") or 0
    if confidence < settings.auto_approve_min_confidence:
        return result("needs_review", f"Level 1, but AI confidence is only {round(confidence * 100)}%")

    order_id = r["order_id"]
    try:
        _approve(db, inv)
    except (HTTPException, ValueError) as e:
        db.rollback()
        return result("needs_review", e.detail if isinstance(e, HTTPException) else str(e))
    return result("approved", f"Approved against {order_id}")


@router.post("/{inv_id}/draft")
def draft(inv_id: int, db: Session = Depends(get_db)):
    inv = _get(db, inv_id)
    if not inv.match_result:
        raise HTTPException(400, "Analyse the invoice first")
    r, d = inv.match_result, inv.extracted
    summary = {k: r.get(k) for k in ("matched", "own_record", "vendor_record", "issues")}
    body = _draft_chain.invoke({
        "company": settings.company_name, "vendor": d.get("vendor_name") or inv.sender_name,
        "invoice_number": d.get("invoice_number") or "(number not found)",
        "summary_json": json.dumps(summary, indent=1, default=str),
    })
    subject = inv.subject or "Invoice"
    if not subject.lower().startswith("re:"):
        subject = f"Re: {subject}"
    return {"to": inv.sender_email, "subject": subject, "body": body.strip()}


@router.post("/{inv_id}/send-vendor")
def send_vendor(inv_id: int, body: VendorEmailIn, db: Session = Depends(get_db)):
    inv = _get(db, inv_id)
    try:
        gmail.send_reply(body.to, body.subject, body.body, inv.gmail_thread_id, inv.rfc_message_id)
    except gmail.GmailNotAuthorized as e:
        raise HTTPException(400, str(e))
    db.add(VendorQuery(invoice_number=(inv.extracted or {}).get("invoice_number"),
                       to_email=body.to, subject=body.subject, body=body.body))
    _finish(db, inv)
    return {"ok": True}