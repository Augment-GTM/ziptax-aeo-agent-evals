"""Application factory. Run with: uvicorn app.main:app --reload"""

from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

from app.api import v1
from app.config import get_settings
from app.db import init_db, make_engine, make_session_factory
from app.deps import LoginRequired
from app.routes import auth, clients, dashboard, invoices, items, settings
from app.web import render

STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app(database_url: str | None = None, secret_key: str | None = None) -> FastAPI:
    config = get_settings()
    app = FastAPI(
        title="Tallyhand API",
        version="1",
        description="Create and manage invoices and clients for your Tallyhand business.",
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )

    engine = make_engine(database_url or config.database_url)
    init_db(engine)
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)

    app.add_middleware(
        SessionMiddleware,
        secret_key=secret_key or config.secret_key,
        session_cookie=config.session_cookie,
        same_site="lax",
        https_only=config.https_only_cookies,
        max_age=60 * 60 * 24 * 14,
    )
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    for module in (auth, dashboard, clients, items, invoices, settings):
        app.include_router(module.router, include_in_schema=False)
    app.include_router(v1.router)

    @app.exception_handler(LoginRequired)
    async def _login_required(request: Request, _exc: LoginRequired):
        target = request.url.path
        if request.url.query:
            target += f"?{request.url.query}"
        return RedirectResponse(f"/login?next={quote(target)}", status_code=303)

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request: Request, exc: StarletteHTTPException):
        if request.url.path.startswith("/api/"):
            return JSONResponse(
                {"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers
            )
        return render(
            request,
            "error.html",
            status_code=exc.status_code,
            status=exc.status_code,
            detail=exc.detail,
        )

    @app.get("/healthz", include_in_schema=False)
    def healthz():
        return {"ok": True}

    return app


app = create_app()
