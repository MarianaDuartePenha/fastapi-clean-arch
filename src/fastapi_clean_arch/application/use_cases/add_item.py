"""Caso de uso: adicionar item a um pedido em rascunho."""

from __future__ import annotations

from fastapi_clean_arch.application.access import require_order_access
from fastapi_clean_arch.application.dto import AddItemInput, OrderOutput
from fastapi_clean_arch.application.ports import Clock, UnitOfWorkFactory
from fastapi_clean_arch.domain.money import Money


class AddItem:
    def __init__(self, *, uow_factory: UnitOfWorkFactory, clock: Clock) -> None:
        self._uow_factory = uow_factory
        self._clock = clock

    def execute(self, data: AddItemInput) -> OrderOutput:
        now = self._clock.now()
        with self._uow_factory() as uow:
            order = require_order_access(
                uow.orders.get(data.order_id),
                requester_id=data.requester_id,
                is_admin=data.is_admin,
            )
            order.add_item(
                product_sku=data.product_sku,
                description=data.description,
                unit_price=Money(data.unit_price_cents),
                quantity=data.quantity,
                now=now,
            )
            uow.orders.save(order)
            uow.commit()
        return OrderOutput.from_entity(order)
