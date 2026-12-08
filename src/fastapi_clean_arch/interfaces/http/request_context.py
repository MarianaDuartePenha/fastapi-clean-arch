"""Contexto de request_id propagado por logs e Problem Details."""

from __future__ import annotations

import re
from contextvars import ContextVar
from uuid import uuid4

_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{7,63}$")
_request_id_var: ContextVar[str] = ContextVar("request_id", default="")


def new_request_id() -> str:
    return uuid4().hex


def accept_or_create_request_id(candidate: str | None) -> str:
    if candidate is not None and _REQUEST_ID_RE.fullmatch(candidate):
        return candidate
    return new_request_id()


def set_request_id(request_id: str) -> None:
    _request_id_var.set(request_id)


def get_request_id() -> str:
    value = _request_id_var.get()
    return value or new_request_id()
