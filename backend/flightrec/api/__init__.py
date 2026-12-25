"""FLIGHTREC ASGI factory. No server, network or database side effects at import."""

import os

import sqlalchemy as sa
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

from flightrec.api.boundary import Boundary, error
from flightrec.api.models import Error, Health
from flightrec.api.routes import router
from flightrec.db.access import Denied
from flightrec.db.config import HEAD, Profile, database, profile
from flightrec.db.v1 import principals, tokens


def ready(conn: sa.Connection, mode: Profile) -> bool:
    if conn.scalar(sa.text("SELECT version_num FROM alembic_version")) != HEAD:
        return False
    stmt = (
        sa.select(tokens.c.id)
        .join(principals, principals.c.id == tokens.c.principal_id)
        .where(
            tokens.c.profile == mode,
            tokens.c.revoked_at.is_(None),
            tokens.c.project_id.is_(None),
            tokens.c.expires_at > sa.func.clock_timestamp(),
            principals.c.active,
            principals.c.operator,
        )
    )
    return conn.scalar(stmt) is not None


def application(engine: sa.Engine, mode: Profile) -> FastAPI:
    app = FastAPI(
        title="FLIGHTREC control plane",
        version="1.0.0",
        docs_url=None,
        redoc_url=None,
        openapi_url="/api/v1/openapi.json",
        redirect_slashes=False,
    )
    app.state.chat_binding = None
    app.state.engine = engine
    app.state.profile = mode
    app.add_middleware(Boundary)
    app.include_router(router)

    @app.exception_handler(Denied)
    async def denied(request: Request, exc: Denied) -> JSONResponse:
        return error(request, exc.status)

    @app.exception_handler(HTTPException)
    async def http(request: Request, exc: HTTPException) -> JSONResponse:
        return error(request, exc.status_code)

    @app.exception_handler(RequestValidationError)
    @app.exception_handler(ValueError)
    async def invalid(request: Request, exc: Exception) -> JSONResponse:
        return error(request, 422)

    @app.exception_handler(sa.exc.SQLAlchemyError)
    async def database_error(request: Request, exc: sa.exc.SQLAlchemyError) -> JSONResponse:
        return error(request, 409 if isinstance(exc, sa.exc.IntegrityError) else 503)

    @app.get("/health/live")
    def live() -> Health:
        return Health(status="ok")

    @app.get("/health/ready", responses={503: {"model": Error}})
    def readiness() -> Health:
        with engine.connect() as conn:
            if not ready(conn, mode):
                raise HTTPException(503)
        return Health(status="ok")

    return app


def create_app() -> FastAPI:
    mode = profile(os.environ)
    engine = database()
    if mode == "production":
        try:
            with engine.connect() as conn:
                if not ready(conn, mode):
                    raise RuntimeError("production bootstrap required")
        except sa.exc.SQLAlchemyError:
            raise RuntimeError("production database unavailable") from None
    return application(engine, mode)
