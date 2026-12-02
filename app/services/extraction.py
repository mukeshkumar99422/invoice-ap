import base64
from typing import Optional

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from ..llm import get_llm
from ..prompts import EXTRACTION_SYSTEM
from . import pdf

REQUIRED = ["invoice_number", "vendor_name", "invoice_date", "product", "total_amount"]


class InvoiceExtraction(BaseModel):
    invoice_number: Optional[str] = Field(None, description="Vendor's invoice identifier")
    vendor_name: Optional[str] = Field(None, description="Legal/trading name of the company issuing the invoice")
    invoice_date: Optional[str] = Field(None, description="Invoice issue date, YYYY-MM-DD")
    product: Optional[str] = Field(None, description="Concise summary of goods/services billed")
    total_amount: Optional[float] = Field(None, description="Grand total payable including tax")
    tax: Optional[float] = Field(None, description="Total tax amount; null if not stated")
    currency: Optional[str] = Field(None, description="ISO currency code if known")
    po_reference: Optional[str] = Field(None, description="Purchase order number cited on the invoice")
    missing_fields: list[str] = Field(default_factory=list, description="Fields that could not be found")
    notes: Optional[str] = Field(None, description="Anything a human should double-check")


def compute_missing(d: dict) -> list[str]:
    return [f for f in REQUIRED if d.get(f) in (None, "")]


def extract_invoice(pdf_bytes: bytes, page_images: list[bytes]) -> dict:
    text = pdf.extract_text(pdf_bytes)[:20000]
    content: list[dict] = [{
        "type": "text",
        "text": (
            "Extract the invoice data.\n\n<text_layer>\n"
            + (text or "(empty: probably a scanned document, rely on the page images)")
            + "\n</text_layer>"
        ),
    }]
    for img in page_images:
        b64 = base64.b64encode(img).decode()
        content.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}})

    structured = get_llm().with_structured_output(InvoiceExtraction)
    result: InvoiceExtraction = structured.invoke(
        [SystemMessage(EXTRACTION_SYSTEM), HumanMessage(content)]
    )
    data = result.model_dump()
    data["missing_fields"] = compute_missing(data)  # trust code over the model
    return data
