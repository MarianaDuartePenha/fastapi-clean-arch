"""Caso de uso: autenticar cliente e emitir JWT."""

from __future__ import annotations

from fastapi_clean_arch.application.dto import LoginInput, TokenOutput
from fastapi_clean_arch.application.errors import InvalidCredentials
from fastapi_clean_arch.application.ports import PasswordHasher, TokenIssuer, UnitOfWorkFactory
from fastapi_clean_arch.application.scopes import ADMIN_SCOPES, CUSTOMER_SCOPES
from fastapi_clean_arch.domain.customer import Email


class AuthenticateCustomer:
    """Login com mensagem genérica e trabalho de hash mesmo para e-mail inexistente.

    Isso reduz enumeração de usuários por diferença de tempo de resposta.
    """

    def __init__(
        self,
        *,
        uow_factory: UnitOfWorkFactory,
        hasher: PasswordHasher,
        token_issuer: TokenIssuer,
    ) -> None:
        self._uow_factory = uow_factory
        self._hasher = hasher
        self._token_issuer = token_issuer

    def execute(self, data: LoginInput) -> TokenOutput:
        try:
            email = Email(data.email)
        except Exception as exc:
            raise InvalidCredentials("credenciais inválidas") from exc

        with self._uow_factory() as uow:
            customer = uow.customers.get_by_email(email)

        if customer is None:
            # Custo de CPU equivalente ao caminho de sucesso; o hash é descartado.
            self._hasher.hash(data.password)
            raise InvalidCredentials("credenciais inválidas")

        if not self._hasher.verify(data.password, customer.password_hash):
            raise InvalidCredentials("credenciais inválidas")

        scopes = ADMIN_SCOPES if customer.is_admin else CUSTOMER_SCOPES
        issued = self._token_issuer.issue(subject=customer.id, scopes=scopes)
        return TokenOutput.from_issued(issued.value, issued.expires_in, issued.scopes)
