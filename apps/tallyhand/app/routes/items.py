from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import current_business, current_user
from app.forms import parse_item_form
from app.models import Business, InvoiceLine, Item, ItemKind, User
from app.services.money import cents_to_input
from app.web import flash, render

router = APIRouter(prefix="/items")

EMPTY_ITEM = {
    "name": "",
    "description": "",
    "unit_label": "",
    "kind": ItemKind.SERVICE.value,
    "unit_price": "",
}


def _get_item(db: Session, business: Business, item_id: int) -> Item:
    item = db.scalar(select(Item).where(Item.id == item_id, Item.business_id == business.id))
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    return item


def _form(request, user, business, values, errors, item, status_code=200):
    return render(
        request,
        "items/form.html",
        status_code=status_code,
        user=user,
        business=business,
        values=values,
        errors=errors,
        item=item,
        kinds=list(ItemKind),
        nav="items",
    )


@router.get("")
def list_items(
    request: Request,
    show: str = "active",
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    stmt = select(Item).where(Item.business_id == business.id)
    if show != "all":
        stmt = stmt.where(Item.archived.is_(False))
    items = db.scalars(stmt.order_by(Item.kind, Item.name)).all()
    return render(
        request,
        "items/list.html",
        user=user,
        business=business,
        items=items,
        show=show,
        nav="items",
    )


@router.get("/new")
def new_item(
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
):
    return _form(request, user, business, dict(EMPTY_ITEM), [], None)


@router.post("/new")
async def create_item(
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    values, errors = parse_item_form(await request.form())
    if errors:
        return _form(request, user, business, values, errors, None, 400)
    item = Item(
        business_id=business.id,
        name=values["name"],
        description=values["description"],
        unit_label=values["unit_label"],
        kind=ItemKind(values["kind"]),
        unit_price_cents=values["unit_price_cents"],
    )
    db.add(item)
    db.commit()
    flash(request, f"Item “{item.name}” added.")
    return RedirectResponse("/items", status_code=303)


@router.get("/{item_id}/edit")
def edit_item(
    item_id: int,
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    item = _get_item(db, business, item_id)
    values = {
        "name": item.name,
        "description": item.description,
        "unit_label": item.unit_label,
        "kind": item.kind.value,
        "unit_price": cents_to_input(item.unit_price_cents),
    }
    return _form(request, user, business, values, [], item)


@router.post("/{item_id}/edit")
async def update_item(
    item_id: int,
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    item = _get_item(db, business, item_id)
    values, errors = parse_item_form(await request.form())
    if errors:
        return _form(request, user, business, values, errors, item, 400)
    item.name = values["name"]
    item.description = values["description"]
    item.unit_label = values["unit_label"]
    item.kind = ItemKind(values["kind"])
    item.unit_price_cents = values["unit_price_cents"]
    db.commit()
    flash(request, "Item updated.")
    return RedirectResponse("/items", status_code=303)


@router.post("/{item_id}/delete")
def delete_item(
    item_id: int,
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    item = _get_item(db, business, item_id)
    in_use = db.scalar(select(func.count(InvoiceLine.id)).where(InvoiceLine.item_id == item.id))
    if in_use:
        item.archived = True
        flash(request, f"“{item.name}” is used on invoices, so it was archived instead.")
    else:
        db.delete(item)
        flash(request, "Item deleted.")
    db.commit()
    return RedirectResponse("/items", status_code=303)


@router.post("/{item_id}/restore")
def restore_item(
    item_id: int,
    request: Request,
    user: User = Depends(current_user),
    business: Business = Depends(current_business),
    db: Session = Depends(get_db),
):
    item = _get_item(db, business, item_id)
    item.archived = False
    db.commit()
    flash(request, f"“{item.name}” restored.")
    return RedirectResponse("/items?show=all", status_code=303)
