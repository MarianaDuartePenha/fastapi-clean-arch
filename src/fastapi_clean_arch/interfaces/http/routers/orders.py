"""Router de pedidos: criação, itens, confirmação e consultas."""

from __future__ import annotations

from dataclasses import asdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status

from fastapi_clean_arch.application.dto import (
    AddItemInput,
    ConfirmOrderInput,
    CreateOrderInput,
    GetOrderInput,
    ListOrdersInput,
    OrderOutput,
)
from fastapi_clean_arch.application.scopes import ORDERS_READ, ORDERS_WRITE
from fastapi_clean_arch.application.use_cases import (
    AddItem,
    ConfirmOrder,
    CreateOrder,
    GetOrder,
    ListOrders,
)
from fastapi_clean_arch.interfaces.http.deps import (
    Principal,
    get_add_item,
    get_confirm_order,
    get_create_order,
    get_get_order,
    get_list_orders,
    require_scopes,
)
from fastapi_clean_arch.interfaces.http.schemas import (
    OrderItemCreate,
    OrderItemResponse,
    OrderPageResponse,
    OrderResponse,
)

router = APIRouter(prefix="/orders", tags=["orders"])

LimitQuery = Annotated[int, Query(ge=1, le=100, description="Itens por página (máx. 100)")]
OffsetQuery = Annotated[int, Query(ge=0, le=1_000_000, description="Deslocamento da paginação")]


def _order_response(dto: OrderOutput) -> OrderResponse:
    payload = asdict(dto)
    items = [OrderItemResponse.model_validate(item) for item in payload.pop("items")]
    return OrderResponse.model_validate({**payload, "items": items})


@router.post(
    "",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Abre um pedido em rascunho para o cliente autenticado",
)
def create_order(
    principal: Annotated[Principal, Depends(require_scopes(ORDERS_WRITE))],
    use_case: Annotated[CreateOrder, Depends(get_create_order)],
    response: Response,
) -> OrderResponse:
    dto = use_case.execute(CreateOrderInput(customer_id=principal.customer_id))
    response.headers["Location"] = f"/orders/{dto.id}"
    return _order_response(dto)


@router.get(
    "",
    response_model=OrderPageResponse,
    summary="Lista pedidos (cliente vê os próprios; admin vê todos)",
)
def list_orders(
    principal: Annotated[Principal, Depends(require_scopes(ORDERS_READ))],
    use_case: Annotated[ListOrders, Depends(get_list_orders)],
    limit: LimitQuery = 20,
    offset: OffsetQuery = 0,
) -> OrderPageResponse:
    page = use_case.execute(
        ListOrdersInput(
            requester_id=principal.customer_id,
            is_admin=principal.is_admin,
            limit=limit,
            offset=offset,
        )
    )
    return OrderPageResponse(
        items=[_order_response(item) for item in page.items],
        total=page.total,
        limit=page.limit,
        offset=page.offset,
    )


@router.get(
    "/{order_id}",
    response_model=OrderResponse,
    summary="Consulta pedido (com ownership no caso de uso)",
    responses={404: {"description": "Pedido inexistente ou de outro cliente"}},
)
def get_order(
    order_id: UUID,
    principal: Annotated[Principal, Depends(require_scopes(ORDERS_READ))],
    use_case: Annotated[GetOrder, Depends(get_get_order)],
) -> OrderResponse:
    dto = use_case.execute(
        GetOrderInput(
            order_id=order_id,
            requester_id=principal.customer_id,
            is_admin=principal.is_admin,
        )
    )
    return _order_response(dto)


@router.post(
    "/{order_id}/items",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Adiciona item a pedido em rascunho",
    responses={409: {"description": "Pedido confirmado, item duplicado ou limite excedido"}},
)
def add_item(
    order_id: UUID,
    payload: OrderItemCreate,
    principal: Annotated[Principal, Depends(require_scopes(ORDERS_WRITE))],
    use_case: Annotated[AddItem, Depends(get_add_item)],
) -> OrderResponse:
    dto = use_case.execute(
        AddItemInput(
            order_id=order_id,
            requester_id=principal.customer_id,
            is_admin=principal.is_admin,
            product_sku=payload.product_sku,
            description=payload.description,
            unit_price_cents=payload.unit_price_cents,
            quantity=payload.quantity,
        )
    )
    return _order_response(dto)


@router.post(
    "/{order_id}/confirm",
    response_model=OrderResponse,
    summary="Confirma o pedido (draft -> confirmed)",
    responses={409: {"description": "Pedido vazio ou já confirmado"}},
)
def confirm_order(
    order_id: UUID,
    principal: Annotated[Principal, Depends(require_scopes(ORDERS_WRITE))],
    use_case: Annotated[ConfirmOrder, Depends(get_confirm_order)],
) -> OrderResponse:
    dto = use_case.execute(
        ConfirmOrderInput(
            order_id=order_id,
            requester_id=principal.customer_id,
            is_admin=principal.is_admin,
        )
    )
    return _order_response(dto)
