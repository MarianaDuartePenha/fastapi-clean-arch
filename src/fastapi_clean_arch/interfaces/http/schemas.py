"""Schemas Pydantic de entrada/saída. Todo input usa ``extra="forbid"``."""

from __future__ import annotations

import re
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

SKU_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9-]{2,31}$"


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class TokenRequest(StrictModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    expires_in: int
    scope: str


class CustomerCreate(StrictModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)

    @field_validator("password")
    @classmethod
    def _password_strength(cls, value: str) -> str:
        if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
            raise ValueError("senha deve conter ao menos uma letra e um número")
        return value


class CustomerResponse(BaseModel):
    id: UUID
    name: str
    email: EmailStr
    role: str
    created_at: datetime


class CustomerPageResponse(BaseModel):
    items: list[CustomerResponse]
    total: int
    limit: int
    offset: int


class OrderItemCreate(StrictModel):
    product_sku: str = Field(pattern=SKU_PATTERN)
    description: str = Field(min_length=1, max_length=120)
    unit_price_cents: int = Field(ge=1, le=10_000_000)
    quantity: int = Field(ge=1, le=99)


class OrderItemResponse(BaseModel):
    product_sku: str
    description: str
    unit_price_cents: int
    quantity: int
    subtotal_cents: int


class OrderResponse(BaseModel):
    id: UUID
    customer_id: UUID
    status: str
    items: list[OrderItemResponse]
    total_cents: int
    created_at: datetime
    updated_at: datetime


class OrderPageResponse(BaseModel):
    items: list[OrderResponse]
    total: int
    limit: int
    offset: int


class HealthResponse(BaseModel):
    status: str
    database: str
