"""Middlewares: request_id, headers de segurança, rate limit e access log."""

from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

from fastapi_clean_arch.application.ports import RateLimiter
from fastapi_clean_arch.config import Settings
from fastapi_clean_arch.interfaces.http.problems import problem_response
from fastapi_clean_arch.interfaces.http.request_context import (
    accept_or_create_request_id,
    set_request_id,
)

logger = logging.getLogger("fastapi_clean_arch.access")

_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "Cache-Control": "no-store",
}

_RATE_LIMIT_EXEMPT = {"/healthz", "/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"}


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Aceita X-Request-ID válido ou gera um; devolve sempre no header."""

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request_id = accept_or_create_request_id(request.headers.get("X-Request-ID"))
        set_request_id(request_id)
        request.state.request_id = request_id
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception(
                "unhandled_error",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                },
            )
            response = problem_response(
                status=500,
                title="Internal Server Error",
                detail="Erro interno. Informe o request_id ao suporte.",
                code="internal_error",
            )
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        response.headers["X-Request-ID"] = request_id
        route = request.scope.get("route")
        route_path = getattr(route, "path", request.url.path)
        logger.info(
            "request_completed",
            extra={
                "request_id": request_id,
                "method": request.method,
                "route": route_path,
                "status": response.status_code,
                "duration_ms": elapsed_ms,
            },
        )
        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        for name, value in _SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Token bucket por IP; ``/auth/token`` tem bucket mais restrito."""

    def __init__(self, app: ASGIApp, *, limiter: RateLimiter, settings: Settings) -> None:
        super().__init__(app)
        self._limiter = limiter
        self._settings = settings

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        path = request.url.path
        if path in _RATE_LIMIT_EXEMPT:
            return await call_next(request)

        settings = self._settings
        if path == "/auth/token":
            capacity = settings.auth_rate_limit_capacity
            refill = settings.auth_rate_limit_refill_per_second
            bucket = "auth"
        else:
            capacity = settings.rate_limit_capacity
            refill = settings.rate_limit_refill_per_second
            bucket = "general"

        client_ip = request.client.host if request.client is not None else "unknown"
        decision = self._limiter.check(
            f"{bucket}:{client_ip}", capacity=capacity, refill_per_second=refill
        )
        if not decision.allowed:
            return problem_response(
                status=429,
                title="Too Many Requests",
                detail="Muitas requisições. Tente novamente em instantes.",
                code="rate_limited",
                headers={"Retry-After": str(decision.retry_after_seconds)},
            )
        return await call_next(request)
