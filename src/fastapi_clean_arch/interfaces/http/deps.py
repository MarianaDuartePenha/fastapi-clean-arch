"""Dependências HTTP: container, token, escopos e casos de uso."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from fastapi_clean_arch.application.errors import AccessDenied
from fastapi_clean_arch.application.ports import AppContainer
from fastapi_clean_arch.application.scopes import ADMIN, has_scope
from fastapi_clean_arch.application.use_cases import (
    AddItem,
    AuthenticateCustomer,
    ConfirmOrder,
    CreateCustomer,
    CreateOrder,
    GetCustomer,
    GetOrder,
    ListCustomers,
    ListOrders,
)

_bearer = HTTPBearer(auto_error=False, description="JWT HS256 emitido por /auth/token")


@dataclass(frozen=True, slots=True)
class Principal:
    customer_id: UUID
    scopes: frozenset[str]
    jti: str

    @property
    def is_admin(self) -> bool:
        return ADMIN in self.scopes


def get_container(request: Request) -> AppContainer:
    container: AppContainer = request.app.state.container
    return container


ContainerDep = Annotated[AppContainer, Depends(get_container)]


def get_principal(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    container: ContainerDep,
) -> Principal:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticação necessária.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    claims = container.token_issuer.verify(credentials.credentials)
    return Principal(customer_id=claims.subject, scopes=claims.scopes, jti=claims.jti)


PrincipalDep = Annotated[Principal, Depends(get_principal)]


def require_scopes(*required: str) -> Callable[..., Principal]:
    def dependency(principal: PrincipalDep) -> Principal:
        missing = [scope for scope in required if not has_scope(principal.scopes, scope)]
        if missing:
            raise AccessDenied("escopo insuficiente para esta operação")
        return principal

    return dependency


def get_create_customer(container: ContainerDep) -> CreateCustomer:
    return CreateCustomer(
        uow_factory=container.uow_factory, hasher=container.hasher, clock=container.clock
    )


def get_authenticate(container: ContainerDep) -> AuthenticateCustomer:
    return AuthenticateCustomer(
        uow_factory=container.uow_factory,
        hasher=container.hasher,
        token_issuer=container.token_issuer,
    )


def get_create_order(container: ContainerDep) -> CreateOrder:
    return CreateOrder(uow_factory=container.uow_factory, clock=container.clock)


def get_add_item(container: ContainerDep) -> AddItem:
    return AddItem(uow_factory=container.uow_factory, clock=container.clock)


def get_confirm_order(container: ContainerDep) -> ConfirmOrder:
    return ConfirmOrder(uow_factory=container.uow_factory, clock=container.clock)


def get_get_order(container: ContainerDep) -> GetOrder:
    return GetOrder(uow_factory=container.uow_factory)


def get_list_orders(container: ContainerDep) -> ListOrders:
    return ListOrders(uow_factory=container.uow_factory)


def get_get_customer(container: ContainerDep) -> GetCustomer:
    return GetCustomer(uow_factory=container.uow_factory)


def get_list_customers(container: ContainerDep) -> ListCustomers:
    return ListCustomers(uow_factory=container.uow_factory)
