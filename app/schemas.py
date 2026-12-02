from datetime import date
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, field_validator


class _Blank2None(BaseModel):
    @field_validator("*", mode="before")
    @classmethod
    def blank_to_none(cls, v):
        return None if isinstance(v, str) and not v.strip() else v


class ExtractedUpdate(_Blank2None):
    invoice_number: Optional[str] = None
    vendor_name: Optional[str] = None
    invoice_date: Optional[date] = None
    product: Optional[str] = None
    total_amount: Optional[float] = None
    tax: Optional[float] = None
    currency: Optional[str] = None
    po_reference: Optional[str] = None


class PurchaseIn(_Blank2None):
    order_id: str
    vendor_name: str
    order_date: date
    product: str
    total_amount: Decimal
    tax: Optional[Decimal] = None


class VendorEmailIn(BaseModel):
    to: str
    subject: str
    body: str
