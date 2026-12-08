"""Caso de uso: confirmar pedido (transição draft -> confirmed)."""

from __future__ import annotations

from fastapi_clean_arch.application.access import require_order_access
from fastapi_clean_arch.application.dto import ConfirmOrderInput, OrderOutput
from fastapi_clean_arch.application.ports import Clock, UnitOfWorkFactory


class ConfirmOrder:
    def __init__(self, *, uow_factory: UnitOfWorkFactory, clock: Clock) -> None:
        self._uow_factory = uow_factory
        self._clock = clock

    def execute(self, data: ConfirmOrderInput) -> OrderOutput:
        now = self._clock.now()
        with self._uow_factory() as uow:
            order = require_order_access(
                uow.orders.get(data.order_id),
                requester_id=data.requester_id,
                is_admin=data.is_admin,
            )
            order.confirm(now=now)
            uow.orders.save(order)
            uow.commit()
        return OrderOutput.from_entity(order)
