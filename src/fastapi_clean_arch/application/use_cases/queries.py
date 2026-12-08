"""Casos de uso de leitura: pedido, listagem de pedidos e clientes."""

from __future__ import annotations

from fastapi_clean_arch.application.access import ensure_pagination, require_order_access
from fastapi_clean_arch.application.dto import (
    CustomerOutput,
    CustomerPageOutput,
    GetCustomerInput,
    GetOrderInput,
    ListCustomersInput,
    ListOrdersInput,
    OrderOutput,
    OrderPageOutput,
)
from fastapi_clean_arch.application.ports import UnitOfWorkFactory
from fastapi_clean_arch.domain.errors import NotFoundError


class GetOrder:
    def __init__(self, *, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def execute(self, data: GetOrderInput) -> OrderOutput:
        with self._uow_factory() as uow:
            order = require_order_access(
                uow.orders.get(data.order_id),
                requester_id=data.requester_id,
                is_admin=data.is_admin,
            )
        return OrderOutput.from_entity(order)


class ListOrders:
    def __init__(self, *, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def execute(self, data: ListOrdersInput) -> OrderPageOutput:
        ensure_pagination(data.limit, data.offset)
        customer_id = None if data.is_admin else data.requester_id
        with self._uow_factory() as uow:
            orders = uow.orders.list(customer_id=customer_id, limit=data.limit, offset=data.offset)
            total = uow.orders.count(customer_id=customer_id)
        return OrderPageOutput(
            items=[OrderOutput.from_entity(order) for order in orders],
            total=total,
            limit=data.limit,
            offset=data.offset,
        )


class GetCustomer:
    def __init__(self, *, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def execute(self, data: GetCustomerInput) -> CustomerOutput:
        if not data.is_admin and data.customer_id != data.requester_id:
            raise NotFoundError("cliente não encontrado")
        with self._uow_factory() as uow:
            customer = uow.customers.get_by_id(data.customer_id)
        if customer is None:
            raise NotFoundError("cliente não encontrado")
        return CustomerOutput.from_entity(customer)


class ListCustomers:
    def __init__(self, *, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def execute(self, data: ListCustomersInput) -> CustomerPageOutput:
        ensure_pagination(data.limit, data.offset)
        with self._uow_factory() as uow:
            customers = uow.customers.list(limit=data.limit, offset=data.offset)
            total = uow.customers.count()
        return CustomerPageOutput(
            items=[CustomerOutput.from_entity(customer) for customer in customers],
            total=total,
            limit=data.limit,
            offset=data.offset,
        )
