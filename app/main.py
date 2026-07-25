from __future__ import annotations

import logging
from collections import defaultdict
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.api.routes import appointments, auth, dashboard, professionals, public, services, users
from app.core.config import Settings, get_settings
from app.core.exceptions import DomainError
from app.core.middleware import SecurityAndRateLimitMiddleware
from app.infrastructure.database import create_database
from app.infrastructure.seed import seed_demo_data

logger = logging.getLogger("agendahub")
STATIC_DIR = Path(__file__).resolve().parent / "static"


def problem_response(
    request: Request,
    *,
    status_code: int,
    title: str,
    detail: str,
    code: str,
    errors=None,
) -> JSONResponse:
    payload = {
        "type": f"https://agendahub.local/errors/{code}",
        "title": title,
        "status": status_code,
        "detail": detail,
        "code": code,
        "traceId": getattr(request.state, "trace_id", None),
    }
    if errors is not None:
        payload["errors"] = errors
    return JSONResponse(status_code=status_code, content=jsonable_encoder(payload))


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or get_settings()
    database = create_database(resolved_settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = resolved_settings
        app.state.database = database
        app.state.metrics = defaultdict(float)
        if resolved_settings.auto_create_db:
            database.create_all()
        if resolved_settings.seed_demo:
            seed_demo_data(database.session_factory)
        yield
        database.dispose()

    app = FastAPI(
        title=resolved_settings.app_name,
        version="2.0.0",
        description="Multi-tenant service scheduling SaaS with JWT authentication, role-based access, audit logs and transactional conflict prevention.",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-Id"],
    )
    app.add_middleware(
        SecurityAndRateLimitMiddleware,
        default_limit=resolved_settings.rate_limit_per_minute,
        auth_limit=resolved_settings.auth_rate_limit_per_minute,
    )

    prefix = resolved_settings.api_prefix
    app.include_router(auth.router, prefix=prefix)
    app.include_router(users.router, prefix=prefix)
    app.include_router(services.router, prefix=prefix)
    app.include_router(professionals.router, prefix=prefix)
    app.include_router(appointments.router, prefix=prefix)
    app.include_router(dashboard.router, prefix=prefix)
    app.include_router(public.router, prefix=prefix)

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.exception_handler(DomainError)
    async def domain_error_handler(request: Request, exc: DomainError):
        return problem_response(
            request,
            status_code=exc.status_code,
            title=exc.title,
            detail=exc.detail,
            code=exc.code,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError):
        return problem_response(
            request,
            status_code=400,
            title="Invalid request",
            detail="One or more fields are invalid.",
            code="validation_error",
            errors=exc.errors(),
        )

    @app.exception_handler(IntegrityError)
    async def integrity_error_handler(request: Request, exc: IntegrityError):
        logger.warning("Database integrity error: %s", exc)
        return problem_response(
            request,
            status_code=409,
            title="Conflict",
            detail="The operation conflicts with existing data.",
            code="database_conflict",
        )

    @app.exception_handler(HTTPException)
    async def http_error_handler(request: Request, exc: HTTPException):
        return problem_response(
            request,
            status_code=exc.status_code,
            title="HTTP error",
            detail=str(exc.detail),
            code="http_error",
        )

    @app.exception_handler(Exception)
    async def unexpected_error_handler(request: Request, exc: Exception):
        logger.exception("Unexpected error: %s", exc)
        return problem_response(
            request,
            status_code=500,
            title="Internal server error",
            detail="An unexpected error occurred. Use the traceId when contacting support.",
            code="internal_error",
        )

    @app.get("/api/health/live", tags=["Health"])
    def live():
        return {"status": "ok"}

    @app.get("/api/health/ready", tags=["Health"])
    def ready(request: Request):
        with request.app.state.database.engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "ready"}

    @app.get("/metrics", response_class=PlainTextResponse, include_in_schema=False)
    def metrics(request: Request) -> str:
        values = request.app.state.metrics
        return "\n".join(
            [
                "# TYPE agendahub_requests_total counter",
                f"agendahub_requests_total {int(values['requests_total'])}",
                "# TYPE agendahub_errors_total counter",
                f"agendahub_errors_total {int(values['errors_total'])}",
                "# TYPE agendahub_request_duration_seconds_total counter",
                f"agendahub_request_duration_seconds_total {values['request_duration_seconds_total']:.6f}",
                "",
            ]
        )

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/{path:path}", include_in_schema=False)
    def spa_fallback(path: str):
        if path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Endpoint not found")
        candidate = STATIC_DIR / path
        if candidate.is_file() and STATIC_DIR in candidate.resolve().parents:
            return FileResponse(candidate)
        return FileResponse(STATIC_DIR / "index.html")

    return app


app = create_app()
