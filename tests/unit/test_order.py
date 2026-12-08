from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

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
from fastapi_clean_arch.domain.order import MAX_ITEMS, Order, OrderStatus

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def make_order() -> Order:
    return Order.create(customer_id=uuid4(), now=NOW)


def add_item(order: Order, sku: str = "SKU-001", quantity: int = 2) -> None:
    order.add_item(
        product_sku=sku,
        description="Produto de teste",
        unit_price=Money(1050),
        quantity=quantity,
        now=NOW,
    )


class TestOrder:
    def test_cria_rascunho_vazio(self) -> None:
        order = make_order()
        assert order.status is OrderStatus.DRAFT
        assert order.items == []
        assert order.total.cents == 0

    def test_total_e_subtotais(self) -> None:
        order = make_order()
        add_item(order, "SKU-001", 2)
        add_item(order, "SKU-002", 1)
        assert order.items[0].subtotal.cents == 2100
        assert order.total.cents == 3150

    def test_sku_normalizado(self) -> None:
        order = make_order()
        add_item(order, "sku-abc")
        assert order.items[0].product_sku == "SKU-ABC"

    def test_rejeita_sku_invalido(self) -> None:
        order = make_order()
        with pytest.raises(InvalidSku):
            add_item(order, "!")

    def test_rejeita_quantidade(self) -> None:
        order = make_order()
        with pytest.raises(InvalidQuantity):
            add_item(order, "SKU-001", 0)
        with pytest.raises(InvalidQuantity):
            add_item(order, "SKU-001", 100)

    def test_rejeita_duplicado(self) -> None:
        order = make_order()
        add_item(order)
        with pytest.raises(DuplicateItem):
            add_item(order)

    def test_limite_de_itens(self) -> None:
        order = make_order()
        for index in range(MAX_ITEMS):
            add_item(order, f"SKU-{index:03d}", 1)
        with pytest.raises(ItemLimitExceeded):
            add_item(order, "SKU-999", 1)

    def test_confirmar_pedido_com_itens(self) -> None:
        order = make_order()
        add_item(order)
        confirmed_at = NOW + timedelta(minutes=5)
        order.confirm(now=confirmed_at)
        assert order.status is OrderStatus.CONFIRMED
        assert order.updated_at == confirmed_at

    def test_confirmar_vazio(self) -> None:
        with pytest.raises(EmptyOrder):
            make_order().confirm(now=NOW)

    def test_nao_adiciona_item_apos_confirmar(self) -> None:
        order = make_order()
        add_item(order)
        order.confirm(now=NOW)
        with pytest.raises(InvalidOrderState):
            add_item(order, "SKU-002")

    def test_nao_confirma_duas_vezes(self) -> None:
        order = make_order()
        add_item(order)
        order.confirm(now=NOW)
        with pytest.raises(InvalidOrderState):
            order.confirm(now=NOW)

    def test_rejeita_data_naive(self) -> None:
        with pytest.raises(InvalidValue):
            Order.create(customer_id=uuid4(), now=datetime(2026, 1, 1))

    def test_limite_no_construtor(self) -> None:
        from fastapi_clean_arch.domain.order import OrderItem

        items = [OrderItem("SKU-001", "x", Money(100), 1) for _ in range(MAX_ITEMS + 1)]
        with pytest.raises(ItemLimitExceeded):
            Order(id=uuid4(), customer_id=uuid4(), items=items, created_at=NOW, updated_at=NOW)
