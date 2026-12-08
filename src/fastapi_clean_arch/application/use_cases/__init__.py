"""Casos de uso da loja_01."""

from fastapi_clean_arch.application.use_cases.add_item import AddItem
from fastapi_clean_arch.application.use_cases.authenticate_customer import AuthenticateCustomer
from fastapi_clean_arch.application.use_cases.confirm_order import ConfirmOrder
from fastapi_clean_arch.application.use_cases.create_customer import CreateCustomer
from fastapi_clean_arch.application.use_cases.create_order import CreateOrder
from fastapi_clean_arch.application.use_cases.queries import (
    GetCustomer,
    GetOrder,
    ListCustomers,
    ListOrders,
)

__all__ = [
    "AddItem",
    "AuthenticateCustomer",
    "ConfirmOrder",
    "CreateCustomer",
    "CreateOrder",
    "GetCustomer",
    "GetOrder",
    "ListCustomers",
    "ListOrders",
]
