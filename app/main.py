"""FastAPI entry point: serves the landing page, static files and the API."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from . import models  # noqa: F401  (ensures models are registered on Base.metadata)
from .database import Base, engine, get_db
from .models import Lead
from .schemas import LeadCreate, LeadOut

logger = logging.getLogger("uvicorn.error")

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create SQLite tables on startup
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Borys Kravchenko — Portfolio", lifespan=lifespan)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
async def index(request: Request):
    return templates.TemplateResponse(request, "index.html")


@app.get("/api/health", tags=["system"])
async def health():
    return {"status": "ok"}


@app.post("/api/submit-lead", response_model=LeadOut, status_code=201, tags=["leads"])
async def submit_lead(payload: LeadCreate, db: Session = Depends(get_db)):
    """Receive a contact-form request, validate it (Pydantic) and store it in SQLite."""
    lead = Lead(
        name=payload.name,
        contact=payload.contact,
        description=payload.description,
        budget=payload.budget,
    )
    try:
        db.add(lead)
        db.commit()
        db.refresh(lead)
    except Exception:
        db.rollback()
        logger.exception("Failed to save lead")
        raise HTTPException(status_code=500, detail="Failed to save the request")

    # Notification stub: log the lead (replace with email/Telegram bot later)
    logger.info("New lead #%s: name=%s contact=%s budget=%s", lead.id, lead.name, lead.contact, lead.budget)

    return lead