"""Escopos OAuth2 usados pela API."""

from __future__ import annotations

ORDERS_READ = "orders:read"
ORDERS_WRITE = "orders:write"
CUSTOMERS_READ = "customers:read"
ADMIN = "admin"

CUSTOMER_SCOPES: frozenset[str] = frozenset({ORDERS_READ, ORDERS_WRITE, CUSTOMERS_READ})
ADMIN_SCOPES: frozenset[str] = frozenset({ADMIN, ORDERS_READ, ORDERS_WRITE, CUSTOMERS_READ})


def has_scope(principal_scopes: frozenset[str], required: str) -> bool:
    """``admin`` é superescopo; os demais precisam estar explícitos no token."""
    return ADMIN in principal_scopes or required in principal_scopes
