"""Adaptadores SQLAlchemy para as portas de repositório."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from fastapi_clean_arch.application.errors import EmailAlreadyRegistered
from fastapi_clean_arch.domain.customer import Customer, Email
from fastapi_clean_arch.domain.order import Order
from fastapi_clean_arch.infrastructure.mappers import (
    apply_order,
    customer_to_domain,
    customer_to_model,
    order_to_domain,
    order_to_model,
)
from fastapi_clean_arch.infrastructure.models import CustomerModel, OrderModel


class SqlAlchemyCustomerRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, customer: Customer) -> None:
        self._session.add(customer_to_model(customer))
        try:
            self._session.flush()
        except IntegrityError as exc:
            # Corrida entre duas requisições de cadastro com o mesmo e-mail.
            raise EmailAlreadyRegistered("e-mail já cadastrado") from exc

    def get_by_id(self, customer_id: UUID) -> Customer | None:
        row = self._session.get(CustomerModel, str(customer_id))
        return customer_to_domain(row) if row is not None else None

    def get_by_email(self, email: Email) -> Customer | None:
        row = self._session.scalar(select(CustomerModel).where(CustomerModel.email == email.value))
        return customer_to_domain(row) if row is not None else None

    def list(self, *, limit: int, offset: int) -> list[Customer]:
        rows = self._session.scalars(
            select(CustomerModel)
            .order_by(CustomerModel.created_at.desc(), CustomerModel.id)
            .limit(limit)
            .offset(offset)
        ).all()
        return [customer_to_domain(row) for row in rows]

    def count(self) -> int:
        return int(self._session.scalar(select(func.count()).select_from(CustomerModel)) or 0)


class SqlAlchemyOrderRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, order: Order) -> None:
        self._session.add(order_to_model(order))
        self._session.flush()

    def get(self, order_id: UUID) -> Order | None:
        row = self._session.get(OrderModel, str(order_id))
        return order_to_domain(row) if row is not None else None

    def save(self, order: Order) -> None:
        row = self._session.get(OrderModel, str(order.id))
        if row is None:
            raise LookupError("pedido não encontrado para atualização")
        apply_order(order, row)
        self._session.flush()

    def list(self, *, customer_id: UUID | None, limit: int, offset: int) -> list[Order]:
        statement = select(OrderModel)
        if customer_id is not None:
            statement = statement.where(OrderModel.customer_id == str(customer_id))
        statement = (
            statement.order_by(OrderModel.created_at.desc(), OrderModel.id)
            .limit(limit)
            .offset(offset)
        )
        rows = self._session.scalars(statement).all()
        return [order_to_domain(row) for row in rows]

    def count(self, *, customer_id: UUID | None) -> int:
        statement = select(func.count()).select_from(OrderModel)
        if customer_id is not None:
            statement = statement.where(OrderModel.customer_id == str(customer_id))
        return int(self._session.scalar(statement) or 0)
