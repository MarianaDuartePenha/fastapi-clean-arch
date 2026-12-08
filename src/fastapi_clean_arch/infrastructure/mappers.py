"""Conversão entre modelos relacionais e agregados de domínio."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from fastapi_clean_arch.domain.customer import Customer, Email, Role
from fastapi_clean_arch.domain.money import Money
from fastapi_clean_arch.domain.order import Order, OrderItem, OrderStatus
from fastapi_clean_arch.infrastructure.models import CustomerModel, OrderItemModel, OrderModel


def as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def customer_to_domain(row: CustomerModel) -> Customer:
    return Customer(
        id=UUID(row.id),
        name=row.name,
        email=Email(row.email),
        password_hash=row.password_hash,
        role=Role(row.role),
        created_at=as_utc(row.created_at),
    )


def customer_to_model(customer: Customer) -> CustomerModel:
    return CustomerModel(
        id=str(customer.id),
        name=customer.name,
        email=customer.email.value,
        password_hash=customer.password_hash,
        role=customer.role.value,
        created_at=customer.created_at,
    )


def order_item_to_domain(row: OrderItemModel) -> OrderItem:
    return OrderItem(
        product_sku=row.product_sku,
        description=row.description,
        unit_price=Money(row.unit_price_cents, row.currency),
        quantity=row.quantity,
    )


def order_to_domain(row: OrderModel) -> Order:
    return Order(
        id=UUID(row.id),
        customer_id=UUID(row.customer_id),
        items=[order_item_to_domain(item) for item in row.items],
        status=OrderStatus(row.status),
        created_at=as_utc(row.created_at),
        updated_at=as_utc(row.updated_at),
    )


def order_to_model(order: Order) -> OrderModel:
    return OrderModel(
        id=str(order.id),
        customer_id=str(order.customer_id),
        status=order.status.value,
        created_at=order.created_at,
        updated_at=order.updated_at,
        items=[_item_to_model(item) for item in order.items],
    )


def apply_order(order: Order, row: OrderModel) -> None:
    """Sincroniza o estado do agregado no registro ORM (delete-orphan nos itens)."""
    row.status = order.status.value
    row.updated_at = order.updated_at
    row.items = [_item_to_model(item) for item in order.items]


def _item_to_model(item: OrderItem) -> OrderItemModel:
    return OrderItemModel(
        product_sku=item.product_sku,
        description=item.description,
        unit_price_cents=item.unit_price.cents,
        currency=item.unit_price.currency,
        quantity=item.quantity,
    )
