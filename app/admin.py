"""Admin panel: password-protected lead management (view/delete).

Auth: single password from ADMIN_PASSWORD env var, session cookie signed
with HMAC-SHA256 (ADMIN_SECRET). If ADMIN_PASSWORD is not set, the whole
panel is disabled (404) — safe default for production.
"""

import base64
import hashlib
import hmac
import os
import time

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from .database import get_db
from .models import Lead

router = APIRouter(prefix="/admin", tags=["admin"])

ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
ADMIN_SECRET = os.getenv("ADMIN_SECRET", "") or ADMIN_PASSWORD or "dev-secret-change-me"
COOKIE_NAME = "admin_session"
SESSION_TTL = 7 * 24 * 3600  # 7 days
PAGE_SIZE = 20


def _enabled() -> bool:
    return bool(ADMIN_PASSWORD)


def _sign(payload: str) -> str:
    return hmac.new(ADMIN_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()


def _make_token() -> str:
    payload = base64.urlsafe_b64encode(str(int(time.time())).encode()).decode()
    return f"{payload}.{_sign(payload)}"


def _valid_token(token: str | None) -> bool:
    if not token or "." not in token:
        return False
    payload, sig = token.rsplit(".", 1)
    if not hmac.compare_digest(sig, _sign(payload)):
        return False
    try:
        ts = int(base64.urlsafe_b64decode(payload.encode()).decode())
    except (ValueError, Exception):
        return False
    return 0 <= time.time() - ts < SESSION_TTL


def _require_auth(request: Request):
    """Raise 404 if panel disabled, or signal redirect-to-login."""
    if not _enabled():
        raise HTTPException(status_code=404)
    if not _valid_token(request.cookies.get(COOKIE_NAME)):
        return RedirectResponse("/admin/login", status_code=303)
    return None


# --- Login / logout ---

@router.get("/login", include_in_schema=False)
async def login_page(request: Request):
    if not _enabled():
        raise HTTPException(status_code=404)
    if _valid_token(request.cookies.get(COOKIE_NAME)):
        return RedirectResponse("/admin", status_code=303)
    return request.app.state.templates.TemplateResponse(request, "admin/login.html", {"error": None})


@router.post("/login", include_in_schema=False)
async def login(request: Request, password: str = Form(...)):
    if not _enabled():
        raise HTTPException(status_code=404)
    if not hmac.compare_digest(password, ADMIN_PASSWORD):
        return request.app.state.templates.TemplateResponse(
            request, "admin/login.html", {"error": "Неверный пароль"}
        )
    response = RedirectResponse("/admin", status_code=303)
    response.set_cookie(
        COOKIE_NAME,
        _make_token(),
        max_age=SESSION_TTL,
        httponly=True,
        samesite="lax",
    )
    return response


@router.get("/logout", include_in_schema=False)
async def logout():
    response = RedirectResponse("/admin/login", status_code=303)
    response.delete_cookie(COOKIE_NAME)
    return response


# --- Leads list ---

@router.get("", include_in_schema=False)
@router.get("/", include_in_schema=False)
async def leads_list(request: Request, page: int = 1, deleted: int = 0, db: Session = Depends(get_db)):
    redirect = _require_auth(request)
    if redirect:
        return redirect

    total = db.query(func.count(Lead.id)).scalar() or 0
    pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(1, min(page, pages))
    leads = (
        db.query(Lead)
        .order_by(Lead.id.desc())
        .offset((page - 1) * PAGE_SIZE)
        .limit(PAGE_SIZE)
        .all()
    )
    return request.app.state.templates.TemplateResponse(
        request,
        "admin/leads.html",
        {"leads": leads, "page": page, "pages": pages, "total": total, "deleted": bool(deleted)},
    )


# --- Lead detail / delete ---

@router.get("/leads/{lead_id}", include_in_schema=False)
async def lead_detail(request: Request, lead_id: int, db: Session = Depends(get_db)):
    redirect = _require_auth(request)
    if redirect:
        return redirect

    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404)
    return request.app.state.templates.TemplateResponse(request, "admin/lead_detail.html", {"lead": lead})


@router.post("/leads/{lead_id}/delete", include_in_schema=False)
async def lead_delete(request: Request, lead_id: int, db: Session = Depends(get_db)):
    redirect = _require_auth(request)
    if redirect:
        return redirect

    lead = db.get(Lead, lead_id)
    if lead:
        db.delete(lead)
        db.commit()
    return RedirectResponse("/admin?deleted=1", status_code=303)