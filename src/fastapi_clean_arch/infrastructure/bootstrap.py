"""Criação idempotente do admin inicial a partir de variáveis de ambiente."""

from __future__ import annotations

from fastapi_clean_arch.application.ports import Clock, PasswordHasher, UnitOfWorkFactory
from fastapi_clean_arch.application.validation import ensure_password_policy
from fastapi_clean_arch.domain.customer import Customer, Email, Role


def ensure_admin(
    *,
    uow_factory: UnitOfWorkFactory,
    hasher: PasswordHasher,
    clock: Clock,
    email: str,
    password: str,
) -> None:
    ensure_password_policy(password)
    normalized = Email(email)
    with uow_factory() as uow:
        if uow.customers.get_by_email(normalized) is not None:
            return
        admin = Customer.create(
            name="Administrador loja_01",
            email=normalized.value,
            password_hash=hasher.hash(password),
            role=Role.ADMIN,
            now=clock.now(),
        )
        uow.customers.add(admin)
        uow.commit()
