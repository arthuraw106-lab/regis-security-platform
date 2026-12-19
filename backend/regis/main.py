"""Main FastAPI application."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from regis.api.v1 import api_router
from regis.core.audit_middleware import AuditLoggingMiddleware
from regis.core.config import get_settings
from regis.core.logging_setup import configure_logging
from regis.core.rate_limit import RateLimitMiddleware
from regis.core.security_middleware import add_security_middleware
from regis.db.session import close_db, close_redis, init_db, init_redis
from regis.orchestration import (
    start_reaper,
    start_relay,
    start_scheduler,
    start_ws_manager,
    stop_reaper,
    stop_relay,
    stop_scheduler,
    stop_ws_manager,
)
from regis.providers.registry import initialize_providers
from prometheus_fastapi_instrumentator import Instrumentator

settings = get_settings()
configure_logging(
    level=settings.logging.level,
    json_output=not settings.logging.pretty,
)

# Prometheus metrics
instrumentator = Instrumentator(
    should_group_status_codes=False,
    should_ignore_untemplated=True,
    should_respect_env_var=True,
    should_instrument_requests_inprogress=True,
    excluded_handlers=["/health", "/ready", "/metrics", "/favicon.ico", "/openapi.json", "/docs", "/redoc"],
    env_var_name="ENABLE_METRICS",
    inprogress_name="http_requests_inprogress",
    inprogress_labels=True,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    await init_db()
    await init_redis()
    await initialize_providers()
    
    # Start orchestration components
    await start_scheduler()
    await start_reaper()
    await start_ws_manager()
    await start_relay()
    
    yield
    
    # Shutdown
    from regis.providers.registry import get_registry

    registry = get_registry()
    await registry.close_all()
    
    # Stop orchestration components
    await stop_ws_manager()
    await stop_reaper()
    await stop_scheduler()
    await stop_relay()
    
    await close_db()
    await close_redis()


app = FastAPI(
    title=settings.project_name,
    version=settings.version,
    openapi_url=f"{settings.api_prefix}/openapi.json",
    docs_url=f"{settings.api_prefix}/docs",
    redoc_url=f"{settings.api_prefix}/redoc",
    lifespan=lifespan,
)

# Prometheus metrics
instrumentator.instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors.allow_origins,
    allow_credentials=settings.cors.allow_credentials,
    allow_methods=settings.cors.allow_methods,
    allow_headers=settings.cors.allow_headers,
)

# Rate Limiting
app.add_middleware(RateLimitMiddleware)

# Security Headers & CSRF
add_security_middleware(
    app,
    settings.security.secret_key,
    csp_policy=settings.security.csp_policy,
    hsts_max_age=settings.security.hsts_max_age,
)

# Audit Logging
app.add_middleware(AuditLoggingMiddleware)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Global exception handler."""
    import logging

    logger = logging.getLogger("regis.error")
    logger.exception("Unhandled exception", exc_info=exc)

    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


app.include_router(api_router, prefix=settings.api_prefix)


@app.get("/")
async def root() -> dict[str, str]:
    """Root endpoint."""
    return {"name": settings.project_name, "version": settings.version}