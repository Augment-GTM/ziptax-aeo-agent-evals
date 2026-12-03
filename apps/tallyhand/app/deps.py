"""Request dependencies: database session, signed-in user, API key auth."""

from __future__ import annotations

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Business, User
from app.security import hash_api_key


class LoginRequired(Exception):
    """Raised by web dependencies; handled by redirecting to the sign-in page."""


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    user_id = request.session.get("user_id")
    if not user_id:
        raise LoginRequired()
    user = db.get(User, user_id)
    if user is None:
        request.session.clear()
        raise LoginRequired()
    return user


def current_business(user: User = Depends(current_user), db: Session = Depends(get_db)) -> Business:
    # Re-load through the same session the route uses so edits are tracked.
    business = db.get(Business, user.business_id)
    assert business is not None
    return business


def api_business(
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> Business:
    key = None
    if authorization and authorization.lower().startswith("bearer "):
        key = authorization[7:].strip()
    elif x_api_key:
        key = x_api_key.strip()
    if not key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing API key",
            headers={"WWW-Authenticate": "Bearer"},
        )
    business = db.scalar(select(Business).where(Business.api_key_hash == hash_api_key(key)))
    if business is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return business
