from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.security import verify_password
from app.web import flash, render

router = APIRouter()


@router.get("/login")
def login_form(request: Request):
    if request.session.get("user_id"):
        return RedirectResponse("/dashboard", status_code=303)
    return render(request, "login.html", email="", error=None)


@router.post("/login")
def login(
    request: Request,
    email: str = Form(""),
    password: str = Form(""),
    db: Session = Depends(get_db),
):
    user = db.scalar(select(User).where(func.lower(User.email) == email.strip().lower()))
    if user is None or not verify_password(password, user.password_hash):
        return render(
            request,
            "login.html",
            status_code=400,
            email=email,
            error="That email and password combination didn't match.",
        )
    request.session.clear()
    request.session["user_id"] = user.id
    next_url = request.query_params.get("next", "")
    target = (
        next_url if next_url.startswith("/") and not next_url.startswith("//") else "/dashboard"
    )
    return RedirectResponse(target, status_code=303)


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    flash(request, "You've been signed out.")
    return RedirectResponse("/login", status_code=303)
