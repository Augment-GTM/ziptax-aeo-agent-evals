from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import current_business, current_user
from app.forms import ADDRESS_FIELDS, parse_business_form
from app.models import Business, User
from app.security import api_key_hint, generate_api_key, hash_api_key
from app.services.numbering import preview_next_number
from app.web import flash, render

router = APIRouter(prefix="/settings")

BUSINESS_FIELDS = (
    "name",
    "email",
    "phone",
    "invoice_prefix",
    "next_invoice_number",
    "payment_terms_days",
    "default_notes",
    *ADDRESS_FIELDS,
)


def _render(request, user, business, values, errors, status_code=200):
    return render(
        request,
        "settings.html",
        status_code=status_code,
        user=user,
        business=business,
        values=values,
        errors=errors,
        new_api_key=request.session.pop("new_api_key", None),
        next_number=preview_next_number(business),
        nav="settings",
    )


@router.get("")
def show_settings(
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
):
    values = {key: getattr(business, key) for key in BUSINESS_FIELDS}
    return _render(request, user, business, values, [])


@router.post("")
async def update_settings(
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    values, errors = parse_business_form(await request.form())
    if errors:
        return _render(request, user, business, values, errors, 400)
    for key, value in values.items():
        setattr(business, key, value)
    db.commit()
    flash(request, "Settings saved.")
    return RedirectResponse("/settings", status_code=303)


@router.post("/api-key")
def rotate_api_key(
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    key = generate_api_key()
    business.api_key_hash = hash_api_key(key)
    business.api_key_hint = api_key_hint(key)
    db.commit()
    request.session["new_api_key"] = key
    flash(request, "A new API key was generated. The previous key no longer works.")
    return RedirectResponse("/settings#api", status_code=303)
