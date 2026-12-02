from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import BASE_DIR
from .db import engine
from .models import Base
from .routers import emails, invoices, purchases, verified

STATIC_DIR = (BASE_DIR / "static").resolve()


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)  # use Alembic once the schema starts evolving
    yield


app = FastAPI(title="Invoice AP", lifespan=lifespan)
app.include_router(emails.router)
app.include_router(invoices.router)
app.include_router(purchases.router)
app.include_router(verified.router)

# health check endpoint
@app.get("/api/health", include_in_schema = False)
def health():
    return {"status": "ok"}

# --- React single-page app (built into /static by `npm run build`) ---
if (STATIC_DIR / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=STATIC_DIR / "assets"), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
def spa(full_path: str):
    """Serve real files (favicon etc.) if they exist, otherwise index.html so that
    client-side routes like /verified or /pending/12 survive a browser refresh."""
    if full_path == "api" or full_path.startswith("api/"):
        raise HTTPException(404, "Not found")
    index = STATIC_DIR / "index.html"
    if not index.is_file():
        raise HTTPException(503, "Frontend not built. Run `npm run build` in /frontend.")
    candidate = (STATIC_DIR / full_path).resolve()
    if full_path and candidate.is_file() and STATIC_DIR in candidate.parents:
        return FileResponse(candidate)
    return FileResponse(index)