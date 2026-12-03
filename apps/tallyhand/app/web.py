"""Template rendering helpers shared by the HTML routes."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from fastapi import Request
from fastapi.templating import Jinja2Templates

from app.services.money import cents_to_input, format_money, format_quantity
from app.us_states import US_STATES

TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"

templates = Jinja2Templates(directory=str(TEMPLATE_DIR))
templates.env.filters["money"] = format_money
templates.env.filters["cents_input"] = cents_to_input
templates.env.filters["qty"] = format_quantity
templates.env.filters["date"] = lambda d: d.strftime("%b %-d, %Y") if d else ""
templates.env.globals["US_STATES"] = US_STATES
templates.env.globals["today"] = date.today
templates.env.globals["zip"] = zip


def flash(request: Request, message: str, kind: str = "success") -> None:
    messages = request.session.setdefault("flash", [])
    messages.append({"kind": kind, "message": message})
    request.session["flash"] = messages


def pop_flashes(request: Request) -> list[dict]:
    return request.session.pop("flash", [])


def render(request: Request, name: str, status_code: int = 200, **context):
    context.setdefault("flashes", pop_flashes(request))
    return templates.TemplateResponse(request, name, context, status_code=status_code)
