"""RolePilot API application factory."""

from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.config import get_settings
from app.core.db import get_engine, session_factory
from app.core.errors import AppError
from app.core.logging import configure_logging, correlation_id_var, log_event, new_correlation_id

logger = logging.getLogger("rolepilot.api")


@asynccontextmanager
async def lifespan(_: FastAPI) -> Any:
    s = get_settings()
    configure_logging(s.log_level)
    if s.is_production:
        problems = s.validate_for_production()
        if problems:
            raise RuntimeError("Refusing to start in production: " + "; ".join(problems))
    try:
        from app.jobs.service import ensure_sources

        with session_factory()() as db:
            ensure_sources(db)
    except Exception as exc:  # DB not migrated yet — health check will report it
        log_event(logger, "startup source registry sync skipped", logging.WARNING, error=type(exc).__name__)
    yield


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(
        title="RolePilot API",
        version="1.1.0",
        description="Personal AI thought-leadership agent and remote job discovery with user-commanded "
                    "applications. All policy, approval and confirmation enforcement happens in this API.",
        lifespan=lifespan,
        openapi_url="/openapi.json",
        docs_url="/docs" if not s.is_production else None,
        redoc_url=None,
    )
    app.add_middleware(CORSMiddleware, allow_origins=s.cors_origins, allow_credentials=True,
                       allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                       allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Correlation-ID"])

    @app.middleware("http")
    async def context_middleware(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        incoming = request.headers.get("x-correlation-id", "")
        cid = incoming if incoming.isalnum() and len(incoming) <= 64 else new_correlation_id()
        token = correlation_id_var.set(cid)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            correlation_id_var.reset(token)
        response.headers["X-Correlation-ID"] = cid
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = response.headers.get("Cache-Control", "no-store")
        if s.is_production:
            response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
        token = correlation_id_var.set(cid)
        log_event(logger, "request", method=request.method, path=request.url.path, status=response.status_code,
                  duration_ms=round((time.perf_counter() - started) * 1000, 1))
        correlation_id_var.reset(token)
        return response

    @app.exception_handler(AppError)
    async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code,
                            content={"error": {"code": exc.code, "message": exc.message, "details": exc.details}})

    @app.exception_handler(RequestValidationError)
    async def validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [{"loc": list(e.get("loc", [])), "msg": e.get("msg"), "type": e.get("type")} for e in exc.errors()]
        return JSONResponse(status_code=422, content={"error": {"code": "invalid_request",
                                                                "message": "Request validation failed",
                                                                "details": {"errors": errors}}})

    @app.exception_handler(Exception)
    async def unhandled(_: Request, exc: Exception) -> JSONResponse:
        log_event(logger, "unhandled error", logging.ERROR, error=type(exc).__name__)
        return JSONResponse(status_code=500, content={"error": {"code": "internal_error",
                                                                "message": "Something went wrong. Please try again.",
                                                                "details": {"correlation_id": correlation_id_var.get()}}})

    @app.get("/health", tags=["health"])
    def health() -> dict[str, Any]:
        return {"status": "ok", "service": "rolepilot-api", "version": app.version}

    @app.get("/health/ready", tags=["health"])
    def ready() -> JSONResponse:
        checks: dict[str, str] = {}
        try:
            with get_engine().connect() as conn:
                conn.execute(text("SELECT 1"))
            checks["database"] = "ok"
        except Exception as exc:
            checks["database"] = f"error:{type(exc).__name__}"
        if not get_settings().celery_task_always_eager:
            try:
                import redis

                redis.Redis.from_url(get_settings().redis_url, socket_timeout=1).ping()
                checks["queue"] = "ok"
            except Exception as exc:
                checks["queue"] = f"error:{type(exc).__name__}"
        ok = all(v == "ok" for v in checks.values())
        return JSONResponse(status_code=200 if ok else 503, content={"status": "ok" if ok else "degraded",
                                                                     "checks": checks})

    from app.api import (
        applications,
        auth,
        commands,
        cv_styles,
        drafts,
        imports,
        integrations,
        jobs,
        mail_accounts,
        misc,
        profile,
        publishing,
        sent_emails,
        system,
        topics,
    )

    for module in (auth, imports, profile, topics, drafts, publishing, integrations, jobs, applications, commands,
                   mail_accounts, sent_emails, cv_styles, misc, system):
        app.include_router(module.router, prefix=s.api_prefix)
    return app


app = create_app()
