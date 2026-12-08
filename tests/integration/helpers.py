"""Helpers compartilhados dos testes de integração."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import jwt
from fastapi.testclient import TestClient
from pydantic import SecretStr

from fastapi_clean_arch.config import Settings

JWT_SECRET = "segredo-de-teste-com-mais-de-32-caracteres"
JWT_ISSUER = "https://auth.loja01.example"
JWT_AUDIENCE = "loja01-api"
ADMIN_EMAIL = "admin@loja01.example"
ADMIN_PASSWORD = "Adm1n-super-segura"
CUSTOMER_PASSWORD = "S3nh4-super-segura"


def build_settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "environment": "test",
        "database_url": "sqlite+pysqlite:///:memory:",
        "jwt_secret": SecretStr(JWT_SECRET),
        "jwt_issuer": JWT_ISSUER,
        "jwt_audience": JWT_AUDIENCE,
        "jwt_ttl_seconds": 900,
        "bootstrap_admin_email": ADMIN_EMAIL,
        "bootstrap_admin_password": SecretStr(ADMIN_PASSWORD),
        "rate_limit_capacity": 10_000,
        "rate_limit_refill_per_second": 10_000.0,
        "auth_rate_limit_capacity": 10_000,
        "auth_rate_limit_refill_per_second": 10_000.0,
        "allowed_hosts": ["testserver"],
        "log_level": "WARNING",
    }
    values.update(overrides)
    return Settings(**values)


def register(
    client: TestClient,
    *,
    email: str = "ana@loja01.example",
    password: str = CUSTOMER_PASSWORD,
    name: str = "Ana Silva",
) -> Any:
    return client.post("/customers", json={"name": name, "email": email, "password": password})


def login_response(client: TestClient, email: str, password: str) -> Any:
    return client.post("/auth/token", json={"email": email, "password": password})


def access_token(client: TestClient, email: str = "ana@loja01.example") -> str:
    password = ADMIN_PASSWORD if email == ADMIN_EMAIL else CUSTOMER_PASSWORD
    response = login_response(client, email, password)
    assert response.status_code == 200, response.text
    token: str = response.json()["access_token"]
    return token


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def ensure_customer(client: TestClient, email: str = "ana@loja01.example") -> str:
    register(client, email=email)
    return access_token(client, email)


def create_order(client: TestClient, token: str, *, expect: int = 201) -> dict[str, Any]:
    response = client.post("/orders", headers=auth(token))
    assert response.status_code == expect, response.text
    payload: dict[str, Any] = response.json()
    return payload


def add_item(
    client: TestClient,
    token: str,
    order_id: str,
    *,
    sku: str = "SKU-001",
    quantity: int = 2,
    unit_price_cents: int = 2590,
    expect: int = 201,
) -> Any:
    return client.post(
        f"/orders/{order_id}/items",
        headers=auth(token),
        json={
            "product_sku": sku,
            "description": "Café especial loja_01",
            "unit_price_cents": unit_price_cents,
            "quantity": quantity,
        },
    )


def forged_token(
    *,
    subject: str | None = None,
    scopes: tuple[str, ...] = ("orders:read",),
    exp_delta_seconds: int = 300,
    audience: str = JWT_AUDIENCE,
    issuer: str = JWT_ISSUER,
    secret: str = JWT_SECRET,
    algorithm: str = "HS256",
    token_type: str = "access",  # noqa: S107 - claim JWT, não senha
) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": subject or str(uuid4()),
        "scope": " ".join(scopes),
        "jti": uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=exp_delta_seconds)).timestamp()),
        "aud": audience,
        "iss": issuer,
        "typ": token_type,
    }
    if algorithm == "none":
        return jwt.encode(payload, key=None, algorithm="none")
    token: str = jwt.encode(payload, secret, algorithm=algorithm)
    return token
