"""Pydantic schemas for the public JSON API. Money is always integer cents."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models import InvoiceStatus
from app.us_states import US_STATES

ZipCode = Annotated[str, Field(pattern=r"^\d{5}(-\d{4})?$", examples=["94107"])]


class Address(BaseModel):
    line1: str = Field(min_length=1, max_length=200)
    line2: str = Field(default="", max_length=200)
    city: str = Field(min_length=1, max_length=100)
    state: str = Field(min_length=2, max_length=2, description="Two-letter USPS code")
    postal_code: ZipCode
    country: str = "US"

    @field_validator("state")
    @classmethod
    def _state(cls, value: str) -> str:
        value = value.upper()
        if value not in US_STATES:
            raise ValueError("must be a US state code")
        return value

    @field_validator("country")
    @classmethod
    def _country(cls, value: str) -> str:
        if value.upper() != "US":
            raise ValueError("only US addresses are supported")
        return "US"


class ShipToAddress(Address):
    name: str = Field(default="", max_length=200)


class ClientCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    contact_name: str = ""
    email: str = Field(default="", pattern=r"^$|^[^@\s]+@[^@\s]+\.[^@\s]+$")
    phone: str = ""
    address: Address


class ClientOut(BaseModel):
    id: int
    name: str
    contact_name: str
    email: str
    phone: str
    address: Address
    created_at: datetime | None = None

    @classmethod
    def from_model(cls, client) -> ClientOut:
        return cls(
            id=client.id,
            name=client.name,
            contact_name=client.contact_name,
            email=client.email,
            phone=client.phone,
            address=Address(
                line1=client.address_line1,
                line2=client.address_line2,
                city=client.city,
                state=client.state,
                postal_code=client.postal_code,
                country=client.country,
            ),
            created_at=client.created_at,
        )


class LineCreate(BaseModel):
    description: str | None = Field(
        default=None, description="Defaults to the catalog item's name when item_id is given"
    )
    quantity: Decimal = Field(default=Decimal("1"), gt=0, max_digits=12, decimal_places=3)
    unit_price_cents: int | None = Field(
        default=None, ge=0, description="Defaults to the catalog item's price when item_id is given"
    )
    item_id: int | None = None


class InvoiceCreate(BaseModel):
    client_id: int
    issue_date: date | None = None
    due_date: date | None = None
    notes: str = ""
    discount_percent: Decimal | None = Field(default=None, ge=0, le=100, decimal_places=2)
    discount_amount_cents: int | None = Field(default=None, ge=0)
    ship_to: ShipToAddress | None = None
    lines: list[LineCreate] = Field(min_length=1)

    @model_validator(mode="after")
    def _one_discount(self) -> InvoiceCreate:
        if self.discount_percent is not None and self.discount_amount_cents is not None:
            raise ValueError("provide discount_percent or discount_amount_cents, not both")
        return self


class LineOut(BaseModel):
    description: str
    quantity: Decimal
    unit_price_cents: int
    amount_cents: int
    item_id: int | None


class PaymentCreate(BaseModel):
    amount_cents: int = Field(gt=0)
    paid_on: date | None = None
    method: str = ""
    reference: str = ""


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    amount_cents: int
    paid_on: date
    method: str
    reference: str


class InvoiceOut(BaseModel):
    id: int
    number: str
    status: InvoiceStatus
    client_id: int
    client_name: str
    currency: str
    issue_date: date
    due_date: date
    notes: str
    ship_to: ShipToAddress | None
    lines: list[LineOut]
    discount_percent: Decimal | None
    discount_amount_cents: int | None
    subtotal_cents: int
    discount_cents: int
    total_cents: int
    amount_paid_cents: int
    balance_due_cents: int
    payments: list[PaymentOut]


class InvoiceSummaryOut(BaseModel):
    id: int
    number: str
    status: InvoiceStatus
    client_id: int
    client_name: str
    issue_date: date
    due_date: date
    total_cents: int
    balance_due_cents: int


class ClientList(BaseModel):
    data: list[ClientOut]
    count: int


class InvoiceList(BaseModel):
    data: list[InvoiceSummaryOut]
    count: int
