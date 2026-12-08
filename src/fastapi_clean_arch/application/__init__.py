"""Casos de uso, portas e DTOs. Depende apenas do domínio."""

from fastapi_clean_arch.application.dto import (
    AddItemInput,
    CreateCustomerInput,
    CreateOrderInput,
    CustomerOutput,
    CustomerPageOutput,
    GetOrderInput,
    ListOrdersInput,
    LoginInput,
    OrderOutput,
    OrderPageOutput,
    TokenOutput,
)

__all__ = [
    "AddItemInput",
    "CreateCustomerInput",
    "CreateOrderInput",
    "CustomerOutput",
    "CustomerPageOutput",
    "GetOrderInput",
    "ListOrdersInput",
    "LoginInput",
    "OrderOutput",
    "OrderPageOutput",
    "TokenOutput",
]
