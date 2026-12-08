"""Agregado de pedido com invariantes de estado e de itens."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from fastapi_clean_arch.domain.errors import (
    DuplicateItem,
    EmptyOrder,
    InvalidOrderState,
    InvalidQuantity,
    InvalidSku,
    InvalidValue,
    ItemLimitExceeded,
)
from fastapi_clean_arch.domain.money import Money

_SKU_RE = re.compile(r"^[A-Z0-9][A-Z0-9-]{2,31}$")
DESCRIPTION_MAX = 120
MAX_ITEMS = 50
MAX_QUANTITY_PER_ITEM = 99


class OrderStatus(StrEnum):
    DRAFT = "draft"
    CONFIRMED = "confirmed"


def _ensure_aware(moment: datetime) -> datetime:
    if moment.tzinfo is None:
        raise InvalidValue("datas de domínio precisam de timezone")
    return moment.astimezone(UTC)


@dataclass(slots=True)
class OrderItem:
    """Linha de pedido; o subtotal é sempre derivado, nunca armazenado."""

    product_sku: str
    description: str
    unit_price: Money
    quantity: int

    def __post_init__(self) -> None:
        sku = self.product_sku.strip().upper()
        if not _SKU_RE.fullmatch(sku):
            raise InvalidSku("SKU deve ter 3 a 32 caracteres [A-Z0-9-] e começar alfanumérico")
        object.__setattr__(self, "product_sku", sku)
        description = " ".join(self.description.split())
        if not 1 <= len(description) <= DESCRIPTION_MAX:
            raise InvalidValue(f"descrição deve ter entre 1 e {DESCRIPTION_MAX} caracteres")
        object.__setattr__(self, "description", description)
        if not isinstance(self.unit_price, Money):
            raise InvalidValue("preço unitário precisa ser Money")
        if (
            isinstance(self.quantity, bool)
            or not isinstance(self.quantity, int)
            or not 1 <= self.quantity <= MAX_QUANTITY_PER_ITEM
        ):
            raise InvalidQuantity(f"quantidade deve estar entre 1 e {MAX_QUANTITY_PER_ITEM}")

    @property
    def subtotal(self) -> Money:
        return self.unit_price.times(self.quantity)


@dataclass(slots=True)
class Order:
    """Pedido do cliente. Só aceita itens enquanto está em ``draft``."""

    id: UUID
    customer_id: UUID
    items: list[OrderItem] = field(default_factory=list)
    status: OrderStatus = OrderStatus.DRAFT
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        self.created_at = _ensure_aware(self.created_at)
        self.updated_at = _ensure_aware(self.updated_at)
        if len(self.items) > MAX_ITEMS:
            raise ItemLimitExceeded(f"pedido aceita no máximo {MAX_ITEMS} itens")

    @classmethod
    def create(cls, *, customer_id: UUID, now: datetime, order_id: UUID | None = None) -> Order:
        moment = _ensure_aware(now)
        return cls(
            id=order_id or uuid4(),
            customer_id=customer_id,
            created_at=moment,
            updated_at=moment,
        )

    @property
    def total(self) -> Money:
        total = Money.zero()
        for item in self.items:
            total = total.add(item.subtotal)
        return total

    def add_item(
        self,
        *,
        product_sku: str,
        description: str,
        unit_price: Money,
        quantity: int,
        now: datetime,
    ) -> OrderItem:
        if self.status is not OrderStatus.DRAFT:
            raise InvalidOrderState("itens só podem ser adicionados a pedidos em rascunho")
        if len(self.items) >= MAX_ITEMS:
            raise ItemLimitExceeded(f"pedido aceita no máximo {MAX_ITEMS} itens")
        normalized_sku = product_sku.strip().upper()
        if any(item.product_sku == normalized_sku for item in self.items):
            raise DuplicateItem(f"SKU {normalized_sku} já existe no pedido")
        item = OrderItem(
            product_sku=normalized_sku,
            description=description,
            unit_price=unit_price,
            quantity=quantity,
        )
        self.items.append(item)
        self.updated_at = _ensure_aware(now)
        return item

    def confirm(self, *, now: datetime) -> None:
        if self.status is not OrderStatus.DRAFT:
            raise InvalidOrderState("somente pedidos em rascunho podem ser confirmados")
        if not self.items:
            raise EmptyOrder("não é possível confirmar um pedido sem itens")
        self.status = OrderStatus.CONFIRMED
        self.updated_at = _ensure_aware(now)
