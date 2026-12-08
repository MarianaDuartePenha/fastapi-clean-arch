"""Regras de acesso compartilhadas pelos casos de uso."""

from __future__ import annotations

from uuid import UUID

from fastapi_clean_arch.domain.errors import InvalidValue, NotFoundError
from fastapi_clean_arch.domain.order import Order


def require_order_access(order: Order | None, *, requester_id: UUID, is_admin: bool) -> Order:
    """Garante ownership no caso de uso, não no router.

    Pedido de outro cliente responde 404 para não confirmar a existência do
    recurso (mitiga enumeração / IDOR). Admin tem acesso irrestrito.
    """
    if order is None:
        raise NotFoundError("pedido não encontrado")
    if not is_admin and order.customer_id != requester_id:
        raise NotFoundError("pedido não encontrado")
    return order


def ensure_pagination(limit: int, offset: int, *, max_limit: int = 100) -> None:
    if not 1 <= limit <= max_limit or offset < 0:
        raise InvalidValue("parâmetros de paginação inválidos")
