# Invoice AP - AI Invoice Verification System

Invoice AP takes vendor invoices that arrive by email as PDFs and turns them into a verified decision. It reads each invoice with an LLM, matches it against your own purchase records, explains every difference it finds, and lets the AP team approve it or write to the vendor in one click. The React frontend guides the reviewer through each step, and the FastAPI backend does the heavy lifting.

## Demo

| Pending invoices | Extraction review |
|---|---|
| ![Email fetch](demo/01-pending-invoices.png) | ![Extraction review](demo/02-extraction-review.png) |

| Matching summary | Write to vendor |
|---|---|
| ![Matching summary](demo/03-matching-summary.png) | ![Write to vendor](demo/04-write-to-vendor.png) |

| Purchase records | Verified invoices |
|---|---|
| ![Purchase records](demo/05-purchase-records.png) | ![Verified invoices](demo/06-verified-invoices.png) |

## Core Idea

An AP person normally opens each PDF, finds the matching purchase order in a spreadsheet, checks that the numbers line up, and decides what to do. That is slow, repetitive and easy to get wrong on a Friday afternoon.

Instead of trusting one LLM prompt to "do everything", the work is split by what each part does best:

1. **Extraction (LLM, vision)** - reads the PDF text layer and page images (clean PDFs and scans alike) and returns structured fields: invoice number, vendor, date, product, total and tax. Anything it cannot find is reported as missing, never invented.
2. **Judgement (LLM)** - looks at the invoice and the recent purchase orders and decides the fuzzy questions: which order is this? Is it the same vendor? The same product? Is it a partial or split invoice?
3. **Checks (plain code)** - everything numeric is deterministic: amount and tax differences, tolerance, remaining balance on part-invoiced orders, duplicate detection, date sanity. The final match level is computed here, not by the model.
4. **Human decision** - the reviewer sees both records side by side with every difference highlighted and explained, then approves or writes to the vendor. Invoices that match perfectly can be cleared in one click with batch processing; everything else always goes to a person.

This keeps each decision explainable: every result lists per-field status, a plain-English list of issues, and the model's reasoning.

## Features

- Fetches vendor emails with PDF attachments directly from Gmail, with a Refetch button
- AI extraction from clean PDFs and scanned invoices, shown next to the invoice image
- Every extracted field can be corrected by the reviewer before analysis
- **One-click batch processing:** runs extract, analyse and approve on every pending invoice, auto-approving only the fully valid (Level 1) ones and leaving the rest for review, with live progress
- Three-level matching with per-field status colours and an issues list
- Handles split invoices by comparing against the remaining balance of an order
- Duplicate invoice detection (same vendor and invoice number already approved)
- AI-drafted, editable email to the vendor, sent as a reply in the original Gmail thread
- Purchase records maintained by CSV/Excel upload or manual entry
- Verified Invoices page with search and running total
- Only the latest 30 days of purchase data is ever sent to the LLM
- PDFs and page images are deleted from S3 once an invoice is processed
- Responsive React interface with Tailwind CSS
- Automatic API docs at `/docs`

## Matching Levels

| Level | Meaning | Actions |
|---|---|---|
| 1 - Matched | Vendor, product, total, tax and date all agree | Approve |
| 2 - Minor differences | Spelling or abbreviation differences, amount or tax within tolerance (default 2%), partial invoice, missing date | Approve or Write to vendor |
| 3 - Significant differences | Different vendor or product, amount outside tolerance, duplicate, missing invoice number, or no matching purchase order | Approve (with confirmation) or Write to vendor |

On approval the invoice is saved together with the matched `order_id`.

## Architecture

```mermaid
flowchart LR
    U[AP team] --> F[React frontend]
    F -- "/api" --> B[FastAPI backend]
    B <--> G[Gmail API]
    B <--> S3[(AWS S3: PDFs and page images)]
    B <--> DB[(AWS RDS PostgreSQL)]
    B <--> L[AWS Bedrock: Claude via LangChain]
```

Flow for one invoice:

```mermaid
flowchart LR
    A[Refetch emails] --> B[Pending list]
    B --> C[Validate: extract and review]
    C --> D[Analyse: match against purchase records]
    D --> E{Level}
    E -- "1" --> F[Approve]
    E -- "2 or 3" --> G[Approve or Write to vendor]
    B -->|"Process all valid invoices"| Z[Extract and analyse each]
    Z --> Y{"Level 1 and fully valid?"}
    Y -- "yes" --> H
    Y -- "no" --> B
    F --> H[(approved_invoices)]
    G --> H
    G --> I[(vendor_queries)]
```

The React build is served by FastAPI from the `static/` folder, so the frontend and the API share one origin and no CORS setup is needed.

## Tech Stack

| Area | Technology |
|---|---|
| Frontend | React 19, Vite, React Router, Tailwind CSS v4 |
| Backend | Python 3.11+, FastAPI, Uvicorn, Pydantic, SQLAlchemy |
| LLM | Claude on AWS Bedrock via LangChain (`ChatBedrockConverse`, structured output) |
| Database | AWS RDS PostgreSQL |
| File storage | AWS S3 (presigned URLs for images) |
| Email | Gmail API (read invoices, send replies) |
| PDF handling | PyMuPDF (text layer and page rendering) |
| Fuzzy matching | RapidFuzz |
| Purchase import | pandas, openpyxl |
| Tooling | uv (Python), npm (frontend) |

## Project Structure

```
.
├── app/                    # FastAPI backend
│   ├── main.py             # app setup, API routers, serves the React build
│   ├── config.py  db.py  models.py  schemas.py  llm.py  prompts.py
│   ├── routers/            # emails, invoices, purchases, verified
│   └── services/           # gmail, s3, pdf, extraction, matching, purchases
├── frontend/               # React + Tailwind source
│   └── src/                # pages, components, api client
├── static/                 # generated by `npm run build` (served by FastAPI)
├── sample_data/purchases.csv
├── demo/                   # README screenshots
├── .env.example
└── pyproject.toml
```

## Getting Started

### Prerequisites

- Python 3.11 or newer and [uv](https://docs.astral.sh/uv/)
- Node.js 20.19+ (or 22.12+) and npm
- An AWS account and an IAM user with an access key (access key ID and secret access key)
- A Google account for the invoice mailbox (used as a test user, see step 3)

### 1. Clone the project

```bash
git clone https://github.com/mukeshkumar99422/invoice-ap.git
cd invoice-ap
```

### 2. Set up AWS

**S3** - create a **private** bucket (block all public access) in your region. No CORS configuration is needed.

**Bedrock** - in the Bedrock console, make sure the Claude model you want is available in your region. The model must support image input. Note its model ID or inference profile ID.

**RDS PostgreSQL** - create an instance with a database named `invoices`. For local development enable public access and allow your IP on port 5432; in production keep it private inside your VPC. Tables are created automatically on first start.

**IAM access key** - create a dedicated IAM user for this app, attach the policy below, then open the user's **Security credentials** tab and choose **Create access key**. Copy the access key ID and secret access key into `.env` in step 4. The secret is shown only once.

The IAM user needs this policy:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {"Effect": "Allow", "Action": ["s3:PutObject","s3:GetObject","s3:DeleteObject","s3:ListBucket"],
     "Resource": ["arn:aws:s3:::YOUR_BUCKET","arn:aws:s3:::YOUR_BUCKET/*"]},
    {"Effect": "Allow", "Action": ["bedrock:InvokeModel","bedrock:InvokeModelWithResponseStream"], "Resource": "*"}
  ]
}
```

Tighten the Bedrock resource to your model ARNs for production. Never commit the access key: `.env` is already listed in `.gitignore`.

### 3. Set up the Gmail API (test mode)

The app uses the Gmail API with the OAuth app left in **Testing** mode, so no Google verification is needed.

1. In Google Cloud Console, create a project and enable the **Gmail API**.
2. Open the **OAuth consent screen** (shown as **Google Auth Platform > Audience** in newer consoles), choose **External**, and keep the publishing status as **Testing**.
3. Under **Test users**, add the Gmail address of the invoice mailbox. Only listed test users can authorise the app.
4. Create **OAuth client ID** credentials of type **Desktop app**, download the JSON, and save it as `secrets/credentials.json`.

Scopes used: `gmail.readonly` (read invoices) and `gmail.send` (reply to vendors).

What to expect in test mode:

- **Unverified app warning.** On the first authorisation Google shows "Google hasn't verified this app". Click **Advanced**, then **Go to (your app name) (unsafe)**, and allow access. This is expected for your own test app.
- **Tokens expire after 7 days.** When refetching or sending starts failing with an authorisation error, delete `secrets/token.json` and run the authorise command again (step 4).
- **Test users only.** Up to 100 test users, each added by hand in the consent screen.
- **Not for production.** For long-term use, publish the app (which requires Google's verification for these scopes) or use an Internal app inside a Google Workspace organisation.

### 4. Run the backend

```bash
uv sync
cp .env.example .env
```

Open `.env` and fill in your values:

```env
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@YOUR-RDS-ENDPOINT:5432/invoices?sslmode=require

AWS_ACCESS_KEY_ID=your_access_key_id
AWS_SECRET_ACCESS_KEY=your_secret_access_key
# AWS_SESSION_TOKEN=your_session_token   # only if you use temporary credentials
AWS_REGION=us-east-1
S3_BUCKET=your-invoice-bucket-name
BEDROCK_MODEL_ID=us.anthropic.claude-sonnet-4-5-20250929-v1:0
COMPANY_NAME=Acme Corp
```

**How AWS credentials are loaded.** The app calls `load_dotenv()` at startup, which copies every value in `.env` into environment variables. boto3 (S3 and Bedrock) reads `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` and `AWS_SESSION_TOKEN` from the environment automatically, so you do not need `aws configure`. The call must run before any boto3 client is created, so it sits at the top of `app/config.py`, which every other module imports first:

```python
# app/config.py
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
```

`python-dotenv` is installed with `pydantic-settings`; run `uv add python-dotenv` to list it explicitly in `pyproject.toml`.

Authorise Gmail once (opens a browser, writes `secrets/token.json`). Repeat this command whenever the test-mode token expires (every 7 days):

```bash
uv run python -m app.services.gmail
```

### 5. Build the frontend

```bash
cd frontend
npm install
npm run build
cd ..
```

The build is written to `static/`, which the backend serves. Before building, put your `logo.png` and `githubLogo.png` in `frontend/src/assets/` and set your repository URL in `frontend/src/config.js`.

### 6. Start the app

```bash
uv run uvicorn app.main:app --reload
```

- App: http://localhost:8000
- API docs: http://localhost:8000/docs

**Frontend development (optional)** - run the backend as above, then in a second terminal:

```bash
cd frontend
npm run dev
```

Open http://localhost:5173. Requests to `/api` are proxied to port 8000, with hot reload for the UI.

### 7. Use the app

1. Open **Purchase Records** and upload `sample_data/purchases.csv` (adjust the dates so they fall within the last 30 days), or add records manually.
2. Email yourself a PDF invoice from a **different** account, then open **Pending Invoices** and click **Refetch emails**.
3. **Fast path:** click **Process all valid invoices** and confirm. Perfect matches are approved automatically and the rest stay in the list with a level badge and a reason.
4. **Manual path** (for the remaining invoices, or if you prefer to review everything): click **Validate**, review the extracted data beside the invoice image and correct anything wrong.
5. Click **Analyse** to see the matching summary.
6. **Approve** the invoice, or choose **Write to vendor**, edit the AI draft and send it.
7. Find approved invoices in **Verified Invoices**.

## Configuration

All settings are environment variables in `.env`.

| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | PostgreSQL connection string | required |
| `AWS_ACCESS_KEY_ID` | IAM user access key ID, loaded with `load_dotenv()` | required |
| `AWS_SECRET_ACCESS_KEY` | IAM user secret access key, loaded with `load_dotenv()` | required |
| `AWS_SESSION_TOKEN` | Only for temporary credentials | optional |
| `S3_BUCKET` | Bucket for PDFs and page images | required |
| `AWS_REGION` | AWS region | `us-east-1` |
| `BEDROCK_MODEL_ID` | Model or inference profile ID | Claude Sonnet 4.5 profile |
| `GMAIL_QUERY` | Which emails to fetch, e.g. `label:invoices has:attachment filename:pdf` | `has:attachment filename:pdf -from:me` |
| `GMAIL_LOOKBACK_DAYS` | How far back to look | `30` |
| `GMAIL_MAX_MESSAGES` | Max emails read per refetch | `100` |
| `MATCH_WINDOW_DAYS` | Purchase history compared and sent to the LLM | `30` |
| `AMOUNT_TOLERANCE_PCT` | Level 2 threshold for amount and tax differences | `2.0` |
| `MAX_CANDIDATES` | Max purchase orders sent to the LLM, ranked by similarity | `40` |
| `AUTO_APPROVE_MIN_CONFIDENCE` | Minimum AI match confidence (0 to 1) for batch processing to auto-approve a Level 1 invoice; `0` disables the check | `0.8` |
| `COMPANY_NAME` | Used in vendor email drafts | `Our Company` |

`total_amount` always means the grand total **including tax**, on both the purchase records and the invoices.

## API Overview

Interactive docs are available at `/docs`.

| Method | Path | Description |
|---|---|---|
| GET | `/api/emails` | List pending invoices |
| POST | `/api/emails/refetch` | Fetch new invoice PDFs from Gmail |
| GET | `/api/invoices/{id}` | Invoice details, image URLs, extraction and match result |
| POST | `/api/invoices/{id}/extract` | Run AI extraction |
| PUT | `/api/invoices/{id}/extracted` | Save the reviewer's corrections |
| POST | `/api/invoices/{id}/analyze` | Match against purchase records |
| POST | `/api/invoices/{id}/approve` | Approve and save with the matched `order_id` |
| POST | `/api/invoices/{id}/auto-process` | Extract, analyse and auto-approve if fully valid (used by batch processing); otherwise leave for review |
| POST | `/api/invoices/{id}/draft` | Generate an email draft for the vendor |
| POST | `/api/invoices/{id}/send-vendor` | Send the email as a reply in the original thread |
| GET / POST | `/api/purchases` | List or add purchase records |
| POST | `/api/purchases/upload` | Upload a CSV/Excel file (upsert by `order_id`) |
| DELETE | `/api/purchases/{order_id}` | Delete a purchase record |
| GET | `/api/verified` | List approved invoices |
| GET | `/api/health` | Liveness check for the hosting platform |

## Database Tables

| Table | Purpose |
|---|---|
| `purchase_orders` | The AP team's own purchase records |
| `pending_invoices` | Invoice PDFs fetched from email, with extraction and match results, until processed |
| `approved_invoices` | Approved invoices with the matched `order_id` and match level |
| `vendor_queries` | Audit log of emails sent to vendors |

## Deployment Notes

- Run the app inside your VPC and keep RDS private. The app has **no authentication**, so do not expose it to the public internet as is.
- Build the frontend (`npm run build`) as part of your deploy so `static/` is present.
- Access keys in `.env` are meant for local development. In production, run on an IAM role (remove the keys from `.env`; boto3 then uses the role automatically) and move secrets and the Gmail token to AWS Secrets Manager.
- Gmail test mode is for development and internal trials. For production, publish the OAuth app (Google verification required) or use an Internal app in Google Workspace.
- Optionally add an S3 lifecycle rule to expire `invoices/` after a few days as a safety net.

## Notes

- Extraction and matching make LLM calls, so a step can take 10 to 30 seconds. The interface shows progress while it runs.
- AI output can be wrong. The review screens exist so that a person decides on every invoice that is not a perfect match, and batch auto-approval is limited to Level 1, non-duplicate, high-confidence invoices.