from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import JSON, Date, DateTime, Index, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class PurchaseOrder(Base):
    """The AP team's own purchase records."""
    __tablename__ = "purchase_orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    vendor_name: Mapped[str] = mapped_column(String(255))
    order_date: Mapped[date] = mapped_column(Date, index=True)
    product: Mapped[str] = mapped_column(Text)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    tax: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    source: Mapped[str] = mapped_column(String(16), default="manual")  # manual | upload
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PendingInvoice(Base):
    """One PDF attachment received by email, awaiting verification."""
    __tablename__ = "pending_invoices"
    __table_args__ = (UniqueConstraint("gmail_message_id", "gmail_part_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    gmail_message_id: Mapped[str] = mapped_column(String(64), index=True)
    gmail_part_key: Mapped[str] = mapped_column(String(64))
    gmail_thread_id: Mapped[Optional[str]] = mapped_column(String(64))
    rfc_message_id: Mapped[Optional[str]] = mapped_column(String(512))
    sender_name: Mapped[Optional[str]] = mapped_column(String(255))
    sender_email: Mapped[Optional[str]] = mapped_column(String(255))
    subject: Mapped[Optional[str]] = mapped_column(Text)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    filename: Mapped[str] = mapped_column(String(255))

    s3_prefix: Mapped[Optional[str]] = mapped_column(String(255))
    file_key: Mapped[Optional[str]] = mapped_column(String(300))
    image_keys: Mapped[list] = mapped_column(JSON, default=list)

    # new -> extracted -> analyzed -> done
    status: Mapped[str] = mapped_column(String(16), default="new", index=True)
    extracted: Mapped[Optional[dict]] = mapped_column(JSON)
    match_result: Mapped[Optional[dict]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ApprovedInvoice(Base):
    """Approved invoice records (the extracted invoice + the matched order_id)."""
    __tablename__ = "approved_invoices"
    __table_args__ = (Index("ix_approved_vendor_invno", "vendor_name", "invoice_number"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[str] = mapped_column(String(64), index=True)
    invoice_number: Mapped[Optional[str]] = mapped_column(String(128))
    vendor_name: Mapped[str] = mapped_column(String(255))
    invoice_date: Mapped[Optional[date]] = mapped_column(Date)
    product: Mapped[Optional[str]] = mapped_column(Text)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    tax: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2))
    match_level: Mapped[int] = mapped_column()
    source_filename: Mapped[Optional[str]] = mapped_column(String(255))
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class VendorQuery(Base):
    """Audit log of emails sent to vendors about discrepancies."""
    __tablename__ = "vendor_queries"

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_number: Mapped[Optional[str]] = mapped_column(String(128))
    to_email: Mapped[str] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
