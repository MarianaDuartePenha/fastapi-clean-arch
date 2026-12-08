"""Erros de domínio da loja_01.

Nenhum erro aqui conhece HTTP: a tradução para status code acontece na camada
de interfaces. Cada erro carrega um ``code`` estável, usado em Problem Details.
"""

from __future__ import annotations


class DomainError(Exception):
    """Erro base de regra de negócio."""

    code = "domain_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class InvalidValue(DomainError):
    """Valor inválido para um value object ou entidade."""

    code = "invalid_value"


class InvalidEmail(InvalidValue):
    code = "invalid_email"


class InvalidMoney(InvalidValue):
    code = "invalid_money"


class InvalidQuantity(InvalidValue):
    code = "invalid_quantity"


class InvalidSku(InvalidValue):
    code = "invalid_sku"


class NotFoundError(DomainError):
    """Recurso inexistente (ou invisível para quem consulta)."""

    code = "not_found"


class ConflictError(DomainError):
    """Conflito com o estado atual do recurso."""

    code = "conflict"


class InvalidOrderState(ConflictError):
    code = "invalid_order_state"


class EmptyOrder(ConflictError):
    code = "empty_order"


class ItemLimitExceeded(ConflictError):
    code = "item_limit_exceeded"


class DuplicateItem(ConflictError):
    code = "duplicate_item"


class ForbiddenError(DomainError):
    """Ação não permitida para o solicitante."""

    code = "forbidden"
