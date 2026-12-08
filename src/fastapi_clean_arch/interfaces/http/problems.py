"""Problem Details (RFC 9457) para todos os erros da API."""

from __future__ import annotations

import logging
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from fastapi_clean_arch.application.errors import AuthenticationError
from fastapi_clean_arch.domain.errors import (
    ConflictError,
    DomainError,
    ForbiddenError,
    InvalidValue,
    NotFoundError,
)
from fastapi_clean_arch.interfaces.http.request_context import get_request_id

logger = logging.getLogger(__name__)

PROBLEM_BASE = "https://api.loja01.example/problems/"
PROBLEM_MEDIA_TYPE = "application/problem+json"


def problem_response(
    *,
    status: int,
    title: str,
    detail: str,
    code: str,
    headers: dict[str, str] | None = None,
    errors: list[dict[str, str]] | None = None,
) -> JSONResponse:
    request_id = get_request_id()
    body: dict[str, Any] = {
        "type": f"{PROBLEM_BASE}{code}",
        "title": title,
        "status": status,
        "detail": detail,
        "instance": f"urn:request:{request_id}",
        "request_id": request_id,
    }
    if errors is not None:
        body["errors"] = errors
    merged_headers = {"Cache-Control": "no-store"}
    if headers:
        merged_headers.update(headers)
    return JSONResponse(
        status_code=status,
        content=body,
        media_type=PROBLEM_MEDIA_TYPE,
        headers=merged_headers,
    )


def _title_for(status: int) -> str:
    try:
        return HTTPStatus(status).phrase
    except ValueError:
        return "Erro"


def _status_for(exc: DomainError) -> tuple[int, str]:
    if isinstance(exc, AuthenticationError):
        return 401, exc.code
    if isinstance(exc, ForbiddenError):
        return 403, exc.code
    if isinstance(exc, NotFoundError):
        return 404, exc.code
    if isinstance(exc, ConflictError):
        return 409, exc.code
    if isinstance(exc, InvalidValue):
        return 400, exc.code
    return 400, exc.code


def _auth_headers(status: int) -> dict[str, str] | None:
    if status == 401:
        return {"WWW-Authenticate": 'Bearer realm="loja01", error="invalid_token"'}
    return None


def _sanitize_validation_errors(exc: RequestValidationError) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    for error in exc.errors()[:20]:
        location = ".".join(str(part) for part in error.get("loc", ()) if part != "body")
        errors.append(
            {
                "field": location or "request",
                "message": str(error.get("msg", "valor inválido")),
                "type": str(error.get("type", "value_error")),
            }
        )
    return errors


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return problem_response(
            status=422,
            title=_title_for(422),
            detail="Requisição inválida. Verifique os campos informados.",
            code="validation_error",
            errors=_sanitize_validation_errors(exc),
        )

    @app.exception_handler(DomainError)
    async def handle_domain_error(request: Request, exc: DomainError) -> JSONResponse:
        status, code = _status_for(exc)
        return problem_response(
            status=status,
            title=_title_for(status),
            detail=exc.message,
            code=code,
            headers=_auth_headers(status),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        detail = exc.detail if isinstance(exc.detail, str) else _title_for(exc.status_code)
        headers = dict(exc.headers or {})
        headers.update(_auth_headers(exc.status_code) or {})
        return problem_response(
            status=exc.status_code,
            title=_title_for(exc.status_code),
            detail=detail,
            code=f"http_{exc.status_code}",
            headers=headers,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "unhandled_error",
            extra={
                "request_id": get_request_id(),
                "method": request.method,
                "path": request.url.path,
            },
        )
        return problem_response(
            status=500,
            title=_title_for(500),
            detail="Erro interno. Informe o request_id ao suporte.",
            code="internal_error",
        )
