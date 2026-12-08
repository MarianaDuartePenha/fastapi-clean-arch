"""Unit of Work por requisição: uma sessão, uma transação explícita."""

from __future__ import annotations

from types import TracebackType

from sqlalchemy.orm import Session, sessionmaker

from fastapi_clean_arch.infrastructure.repositories import (
    SqlAlchemyCustomerRepository,
    SqlAlchemyOrderRepository,
)


class SqlAlchemyUnitOfWork:
    """Abre a sessão no ``with`` e garante rollback em qualquer exceção."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory
        self._session: Session | None = None
        self._customers: SqlAlchemyCustomerRepository | None = None
        self._orders: SqlAlchemyOrderRepository | None = None

    def __enter__(self) -> SqlAlchemyUnitOfWork:
        session = self._session_factory()
        self._session = session
        self._customers = SqlAlchemyCustomerRepository(session)
        self._orders = SqlAlchemyOrderRepository(session)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        try:
            if exc is not None:
                self.rollback()
        finally:
            if self._session is not None:
                self._session.close()
            self._session = None
            self._customers = None
            self._orders = None

    @property
    def customers(self) -> SqlAlchemyCustomerRepository:
        if self._customers is None:
            raise RuntimeError("unit of work não iniciada; use 'with'")
        return self._customers

    @property
    def orders(self) -> SqlAlchemyOrderRepository:
        if self._orders is None:
            raise RuntimeError("unit of work não iniciada; use 'with'")
        return self._orders

    def commit(self) -> None:
        if self._session is None:
            raise RuntimeError("unit of work não iniciada; use 'with'")
        self._session.commit()

    def rollback(self) -> None:
        if self._session is not None:
            self._session.rollback()
