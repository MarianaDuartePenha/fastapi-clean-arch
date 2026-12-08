"""DTOs de entrada e saída dos casos de uso (sem PII além do necessário)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from fastapi_clean_arch.domain.customer import Customer, Role
from fastapi_clean_arch.domain.order import Order, OrderStatus


@dataclass(frozen=True, slots=True)
class CreateCustomerInput:
    name: str
    email: str
    password: str


@dataclass(frozen=True, slots=True)
class LoginInput:
    email: str
    password: str


@dataclass(frozen=True, slots=True)
class CreateOrderInput:
    customer_id: UUID


@dataclass(frozen=True, slots=True)
class AddItemInput:
    order_id: UUID
    requester_id: UUID
    is_admin: bool
    product_sku: str
    description: str
    unit_price_cents: int
    quantity: int


@dataclass(frozen=True, slots=True)
class ConfirmOrderInput:
    order_id: UUID
    requester_id: UUID
    is_admin: bool


@dataclass(frozen=True, slots=True)
class GetOrderInput:
    order_id: UUID
    requester_id: UUID
    is_admin: bool


@dataclass(frozen=True, slots=True)
class ListOrdersInput:
    requester_id: UUID
    is_admin: bool
    limit: int = 20
    offset: int = 0


@dataclass(frozen=True, slots=True)
class GetCustomerInput:
    customer_id: UUID
    requester_id: UUID
    is_admin: bool


@dataclass(frozen=True, slots=True)
class ListCustomersInput:
    limit: int = 20
    offset: int = 0


@dataclass(frozen=True, slots=True)
class CustomerOutput:
    id: UUID
    name: str
    email: str
    role: str
    created_at: datetime

    @classmethod
    def from_entity(cls, customer: Customer) -> CustomerOutput:
        return cls(
            id=customer.id,
            name=customer.name,
            email=customer.email.value,
            role=customer.role.value,
            created_at=customer.created_at,
        )


@dataclass(frozen=True, slots=True)
class CustomerPageOutput:
    items: list[CustomerOutput]
    total: int
    limit: int
    offset: int


@dataclass(frozen=True, slots=True)
class OrderItemOutput:
    product_sku: str
    description: str
    unit_price_cents: int
    quantity: int
    subtotal_cents: int


@dataclass(frozen=True, slots=True)
class OrderOutput:
    id: UUID
    customer_id: UUID
    status: str
    items: list[OrderItemOutput]
    total_cents: int
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_entity(cls, order: Order) -> OrderOutput:
        return cls(
            id=order.id,
            customer_id=order.customer_id,
            status=OrderStatus(order.status).value,
            items=[
                OrderItemOutput(
                    product_sku=item.product_sku,
                    description=item.description,
                    unit_price_cents=item.unit_price.cents,
                    quantity=item.quantity,
                    subtotal_cents=item.subtotal.cents,
                )
                for item in order.items
            ],
            total_cents=order.total.cents,
            created_at=order.created_at,
            updated_at=order.updated_at,
        )


@dataclass(frozen=True, slots=True)
class OrderPageOutput:
    items: list[OrderOutput]
    total: int
    limit: int
    offset: int


@dataclass(frozen=True, slots=True)
class TokenOutput:
    access_token: str
    token_type: str
    expires_in: int
    scope: str

    @classmethod
    def from_issued(cls, token_value: str, expires_in: int, scopes: frozenset[str]) -> TokenOutput:
        return cls(
            access_token=token_value,
            token_type="bearer",  # noqa: S106 - tipo de token OAuth2, não um segredo
            expires_in=expires_in,
            scope=" ".join(sorted(scopes)),
        )


__all__ = [
    "AddItemInput",
    "ConfirmOrderInput",
    "CreateCustomerInput",
    "CreateOrderInput",
    "CustomerOutput",
    "CustomerPageOutput",
    "GetCustomerInput",
    "GetOrderInput",
    "ListCustomersInput",
    "ListOrdersInput",
    "LoginInput",
    "OrderItemOutput",
    "OrderOutput",
    "OrderPageOutput",
    "Role",
    "TokenOutput",
]
