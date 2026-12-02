"""Gmail API integration (read invoices, send replies).

Authorise once with:  uv run python -m app.services.gmail
"""
import base64
from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import parseaddr
from uuid import uuid4

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import PendingInvoice
from . import s3

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
]


class GmailNotAuthorized(RuntimeError):
    pass


def authorize_interactively() -> None:
    flow = InstalledAppFlow.from_client_secrets_file(str(settings.gmail_credentials_file), SCOPES)
    creds = flow.run_local_server(port=0)
    settings.gmail_token_file.write_text(creds.to_json())
    print(f"Saved token to {settings.gmail_token_file}")


def get_service():
    token = settings.gmail_token_file
    if not token.exists():
        raise GmailNotAuthorized(
            "Gmail is not authorised yet. Run: uv run python -m app.services.gmail"
        )
    creds = Credentials.from_authorized_user_file(str(token), SCOPES)
    if not creds.valid:
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            token.write_text(creds.to_json())
        else:
            raise GmailNotAuthorized("Gmail token expired. Re-run: uv run python -m app.services.gmail")
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def _walk(part: dict):
    yield part
    for sub in part.get("parts", []) or []:
        yield from _walk(sub)


def fetch_new_invoices(db: Session) -> int:
    """Pull PDF attachments from recent emails; store originals in S3. Returns #new rows."""
    service = get_service()
    query = f"{settings.gmail_query} newer_than:{settings.gmail_lookback_days}d"

    ids: list[str] = []
    page_token = None
    while len(ids) < settings.gmail_max_messages:
        resp = service.users().messages().list(
            userId="me", q=query, maxResults=min(100, settings.gmail_max_messages), pageToken=page_token
        ).execute()
        ids += [m["id"] for m in resp.get("messages", [])]
        page_token = resp.get("nextPageToken")
        if not page_token:
            break

    added = 0
    for mid in ids[: settings.gmail_max_messages]:
        # Already ingested (even if since processed)? skip without calling Gmail again.
        if db.scalar(select(PendingInvoice.id).where(PendingInvoice.gmail_message_id == mid).limit(1)):
            continue

        msg = service.users().messages().get(userId="me", id=mid, format="full").execute()
        headers = {h["name"].lower(): h["value"] for h in msg["payload"].get("headers", [])}
        name, addr = parseaddr(headers.get("from", ""))
        received = datetime.fromtimestamp(int(msg["internalDate"]) / 1000, tz=timezone.utc)

        for part in _walk(msg["payload"]):
            filename = part.get("filename") or ""
            attachment_id = part.get("body", {}).get("attachmentId")
            if not attachment_id or not filename.lower().endswith(".pdf"):
                continue

            att = service.users().messages().attachments().get(
                userId="me", messageId=mid, id=attachment_id
            ).execute()
            data = base64.urlsafe_b64decode(att["data"])

            prefix = f"invoices/{uuid4().hex}"
            file_key = f"{prefix}/original.pdf"
            s3.upload_bytes(file_key, data, "application/pdf")

            db.add(PendingInvoice(
                gmail_message_id=mid,
                gmail_part_key=str(part.get("partId", "0")),  # attachmentId is not stable; partId is
                gmail_thread_id=msg.get("threadId"),
                rfc_message_id=headers.get("message-id"),
                sender_name=name or addr,
                sender_email=addr,
                subject=headers.get("subject", "(no subject)"),
                received_at=received,
                filename=filename,
                s3_prefix=prefix,
                file_key=file_key,
                image_keys=[],
                status="new",
            ))
            added += 1
        db.commit()
    return added


def send_reply(to: str, subject: str, body: str, thread_id: str | None, rfc_message_id: str | None) -> None:
    service = get_service()
    m = EmailMessage()
    m["To"] = to
    m["Subject"] = subject
    if rfc_message_id:
        m["In-Reply-To"] = rfc_message_id
        m["References"] = rfc_message_id
    m.set_content(body)
    payload = {"raw": base64.urlsafe_b64encode(m.as_bytes()).decode()}
    if thread_id:
        payload["threadId"] = thread_id
    service.users().messages().send(userId="me", body=payload).execute()


if __name__ == "__main__":
    authorize_interactively()
