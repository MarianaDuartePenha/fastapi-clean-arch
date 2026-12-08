"""Caso de uso: cadastrar cliente."""

from __future__ import annotations

from fastapi_clean_arch.application.dto import CreateCustomerInput, CustomerOutput
from fastapi_clean_arch.application.errors import EmailAlreadyRegistered
from fastapi_clean_arch.application.ports import Clock, PasswordHasher, UnitOfWorkFactory
from fastapi_clean_arch.application.validation import ensure_password_policy
from fastapi_clean_arch.domain.customer import Customer, Email, Role


class CreateCustomer:
    def __init__(
        self,
        *,
        uow_factory: UnitOfWorkFactory,
        hasher: PasswordHasher,
        clock: Clock,
    ) -> None:
        self._uow_factory = uow_factory
        self._hasher = hasher
        self._clock = clock

    def execute(self, data: CreateCustomerInput) -> CustomerOutput:
        ensure_password_policy(data.password)
        email = Email(data.email)
        password_hash = self._hasher.hash(data.password)
        now = self._clock.now()

        with self._uow_factory() as uow:
            if uow.customers.get_by_email(email) is not None:
                raise EmailAlreadyRegistered("e-mail já cadastrado")
            customer = Customer.create(
                name=data.name,
                email=email.value,
                password_hash=password_hash,
                role=Role.CUSTOMER,
                now=now,
            )
            uow.customers.add(customer)
            uow.commit()

        return CustomerOutput.from_entity(customer)
