"""Composition root: o único módulo que conhece todas as camadas."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Callable
from typing import AsyncContextManager
from contextlib import asynccontextmanager
from dataclasses import dataclass

from fastapi import FastAPI
from sqlalchemy import Engine, text

from fastapi_clean_arch.application.ports import (
    Clock,
    PasswordHasher,
    RateLimiter,
    TokenIssuer,
    UnitOfWorkFactory,
)
from fastapi_clean_arch.config import Settings
from fastapi_clean_arch.infrastructure.bootstrap import ensure_admin
from fastapi_clean_arch.infrastructure.db import (
    create_engine_from_settings,
    create_session_factory,
)
from fastapi_clean_arch.infrastructure.logging import configure_logging
from fastapi_clean_arch.infrastructure.models import Base
from fastapi_clean_arch.infrastructure.rate_limit import InMemoryTokenBucketRateLimiter
from fastapi_clean_arch.infrastructure.security import (
    JwtTokenIssuer,
    ScryptPasswordHasher,
    SystemClock,
)
from fastapi_clean_arch.infrastructure.unit_of_work import SqlAlchemyUnitOfWork
from fastapi_clean_arch.interfaces.http.app import create_app

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class Container:
    settings: Settings
    engine: Engine
    uow_factory: UnitOfWorkFactory
    hasher: PasswordHasher
    token_issuer: TokenIssuer
    clock: Clock
    rate_limiter: RateLimiter

    def dispose(self) -> None:
        self.engine.dispose()


def build_container(settings: Settings) -> Container:
    engine = create_engine_from_settings(settings)
    session_factory = create_session_factory(engine)
    clock = SystemClock()

    def uow_factory() -> SqlAlchemyUnitOfWork:
        return SqlAlchemyUnitOfWork(session_factory)

    return Container(
        settings=settings,
        engine=engine,
        uow_factory=uow_factory,
        hasher=ScryptPasswordHasher(),
        token_issuer=JwtTokenIssuer(
            secret=settings.jwt_secret.get_secret_value(),
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            ttl_seconds=settings.jwt_ttl_seconds,
            clock=clock,
        ),
        clock=clock,
        rate_limiter=InMemoryTokenBucketRateLimiter(),
    )


def _healthcheck(container: Container) -> bool:
    try:
        with container.engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:
        logger.exception("healthcheck_failed")
        return False
    return True


def _lifespan(
    settings: Settings, container: Container
) -> Callable[[FastAPI], AsyncContextManager[None]]:
    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        Base.metadata.create_all(container.engine)
        if settings.bootstrap_admin_email and settings.bootstrap_admin_password:
            ensure_admin(
                uow_factory=container.uow_factory,
                hasher=container.hasher,
                clock=container.clock,
                email=settings.bootstrap_admin_email,
                password=settings.bootstrap_admin_password.get_secret_value(),
            )
        yield
        container.dispose()

    return lifespan


def build_app(settings: Settings | None = None) -> FastAPI:
    """Monta settings, container, lifespan e a aplicação HTTP."""
    resolved = settings or Settings()
    configure_logging(resolved.log_level)
    container = build_container(resolved)
    return create_app(
        resolved,
        container=container,
        lifespan=_lifespan(resolved, container),
        healthcheck=lambda: _healthcheck(container),
    )
