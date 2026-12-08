from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from fastapi_clean_arch.config import Settings
from fastapi_clean_arch.composition import build_app
from tests.integration.helpers import build_settings


@pytest.fixture
def settings() -> Settings:
    return build_settings()


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    app = build_app(settings=settings)
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
