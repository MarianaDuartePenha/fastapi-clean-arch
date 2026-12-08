"""Logs estruturados em JSON, sem PII, e helpers de mascaramento."""

from __future__ import annotations

import hashlib
import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any, ClassVar


def mask_email(email: str) -> str:
    local, separator, domain = email.strip().partition("@")
    if not separator or not local or not domain:
        return "***"
    return f"{local[0]}***@{domain}"


def mask_document(document: str) -> str:
    digits = "".join(character for character in document if character.isdigit())
    if len(digits) < 4:
        return "***"
    return f"***.***.***-{digits[-2:]}"


def mask_card(number: str) -> str:
    digits = "".join(character for character in number if character.isdigit())
    if len(digits) < 4:
        return "****"
    return f"**** **** **** {digits[-4:]}"


def hash_identifier(value: str, *, salt: str) -> str:
    """Pseudonimiza IP/e-mail para correlação sem guardar o dado original."""
    return hashlib.sha256(f"{salt}:{value}".encode()).hexdigest()[:16]


class JsonFormatter(logging.Formatter):
    """Uma linha JSON por evento; campos extras conhecidos são preservados."""

    _ALLOWED_EXTRA: ClassVar[set[str]] = {
        "request_id",
        "method",
        "path",
        "status",
        "duration_ms",
        "client_hash",
        "route",
        "event",
        "count",
    }

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key in self._ALLOWED_EXTRA:
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_logging(level: str = "INFO") -> None:
    root = logging.getLogger()
    if any(isinstance(handler.formatter, JsonFormatter) for handler in root.handlers):
        root.setLevel(level.upper())
        return
    handler = logging.StreamHandler(stream=sys.stdout)
    handler.setFormatter(JsonFormatter())
    root.handlers = [handler]
    root.setLevel(level.upper())
