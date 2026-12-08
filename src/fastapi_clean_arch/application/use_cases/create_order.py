"""Caso de uso: abrir pedido para o próprio cliente."""

from __future__ import annotations

from fastapi_clean_arch.application.dto import CreateOrderInput, OrderOutput
from fastapi_clean_arch.application.ports import Clock, UnitOfWorkFactory
from fastapi_clean_arch.domain.errors import NotFoundError
from fastapi_clean_arch.domain.order import Order


class CreateOrder:
    def __init__(self, *, uow_factory: UnitOfWorkFactory, clock: Clock) -> None:
        self._uow_factory = uow_factory
        self._clock = clock

    def execute(self, data: CreateOrderInput) -> OrderOutput:
        now = self._clock.now()
        with self._uow_factory() as uow:
            if uow.customers.get_by_id(data.customer_id) is None:
                raise NotFoundError("cliente não encontrado")
            order = Order.create(customer_id=data.customer_id, now=now)
            uow.orders.add(order)
            uow.commit()
        return OrderOutput.from_entity(order)
