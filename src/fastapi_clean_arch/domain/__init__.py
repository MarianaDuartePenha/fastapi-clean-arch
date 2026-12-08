"""Núcleo de domínio da loja_01: puro, sem FastAPI, SQLAlchemy ou I/O."""

from fastapi_clean_arch.domain.customer import Customer, Email, Role
from fastapi_clean_arch.domain.money import Money
from fastapi_clean_arch.domain.order import Order, OrderItem, OrderStatus

__all__ = ["Customer", "Email", "Money", "Order", "OrderItem", "OrderStatus", "Role"]
