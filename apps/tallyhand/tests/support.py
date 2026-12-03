"""Shared helpers for building an isolated app + database per test."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.main import create_app
from app.models import Business, Client, Invoice
from scripts.seed import BUSINESSES, SEED_PASSWORD, seed

NORTHBEAM = BUSINESSES[0]
COPPERLINE = BUSINESSES[1]


@dataclass
class Env:
    app: FastAPI
    client: TestClient

    def session(self) -> Session:
        return self.app.state.session_factory()

    def business(self, name: str) -> Business:
        with self.session() as s:
            return s.scalar(select(Business).where(Business.name == name))

    def first_invoice(self, business_name: str) -> Invoice:
        with self.session() as s:
            biz = s.scalar(select(Business).where(Business.name == business_name))
            return s.scalar(
                select(Invoice).where(Invoice.business_id == biz.id).order_by(Invoice.id)
            )

    def first_client(self, business_name: str) -> Client:
        with self.session() as s:
            biz = s.scalar(select(Business).where(Business.name == business_name))
            return s.scalar(select(Client).where(Client.business_id == biz.id).order_by(Client.id))

    def login(self, email: str, password: str = SEED_PASSWORD):
        return self.client.post(
            "/login", data={"email": email, "password": password}, follow_redirects=False
        )


def make_env(*, seeded: bool = True, today: date | None = None) -> Env:
    app = create_app("sqlite://", secret_key="test-secret")
    if seeded:
        with app.state.session_factory() as session:
            seed(session, today=today)
    return Env(app=app, client=TestClient(app))


def api_headers(spec: dict = NORTHBEAM) -> dict[str, str]:
    return {"Authorization": f"Bearer {spec['api_key']}"}
