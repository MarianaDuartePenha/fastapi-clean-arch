"""Fábrica da aplicação FastAPI (wiring HTTP, sem detalhes de infraestrutura).

A montagem de banco, logging e seed é feita em ``composition.py``, que é o
composition root e o único módulo autorizado a importar todas as camadas.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import AsyncContextManager

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from fastapi_clean_arch.application.ports import AppContainer
from fastapi_clean_arch.config import Settings
from fastapi_clean_arch.interfaces.http.middleware import (
    RateLimitMiddleware,
    RequestContextMiddleware,
    SecurityHeadersMiddleware,
)
from fastapi_clean_arch.interfaces.http.problems import register_exception_handlers
from fastapi_clean_arch.interfaces.http.routers import auth, customers, orders


def create_app(
    settings: Settings,
    *,
    container: AppContainer,
    lifespan: Callable[[FastAPI], AsyncContextManager[None]],
    healthcheck: Callable[[], bool],
) -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="API de pedidos da loja_01 — Clean Architecture, JWT e Problem Details.",
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.docs_enabled else None,
        debug=settings.debug,
        lifespan=lifespan,
    )
    app.state.container = container
    app.state.settings = settings

    app.add_middleware(
        RateLimitMiddleware,
        limiter=container.rate_limiter,
        settings=settings,
    )
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)

    register_exception_handlers(app)
    app.include_router(auth.router)
    app.include_router(customers.router)
    app.include_router(orders.router)

    @app.get("/healthz", tags=["ops"], include_in_schema=False)
    def healthz() -> JSONResponse:
        if healthcheck():
            return JSONResponse(status_code=200, content={"status": "ok", "database": "up"})
        return JSONResponse(
            status_code=503, content={"status": "unavailable", "database": "down"}
        )

    return app
