from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.orm import Session

from tests.integration.helpers import (
    CUSTOMER_PASSWORD,
    add_item,
    auth,
    build_settings,
    create_order,
    ensure_customer,
)


class TestPlatform:
    def test_healthz(self, client: TestClient) -> None:
        response = client.get("/healthz")
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "database": "up"}

    def test_rota_inexistente_vira_problem_details(self, client: TestClient) -> None:
        response = client.get("/nao-existe")
        assert response.status_code == 404
        assert response.headers["content-type"].startswith("application/problem+json")
        assert response.json()["request_id"] == response.headers["X-Request-ID"]

    def test_metodo_nao_permitido(self, client: TestClient) -> None:
        response = client.request("DELETE", "/orders")
        assert response.status_code == 405
        assert response.json()["status"] == 405

    def test_request_id_do_cliente_e_preservado(self, client: TestClient) -> None:
        response = client.get("/healthz", headers={"X-Request-ID": "req-12345678"})
        assert response.headers["X-Request-ID"] == "req-12345678"

    def test_request_id_invalido_e_substituido(self, client: TestClient) -> None:
        response = client.get("/healthz", headers={"X-Request-ID": "curto"})
        assert response.headers["X-Request-ID"] != "curto"
        assert len(response.headers["X-Request-ID"]) == 32

    def test_security_headers_em_sucesso_e_erro(self, client: TestClient) -> None:
        for response in (client.get("/healthz"), client.get("/orders")):
            assert response.headers["X-Content-Type-Options"] == "nosniff"
            assert response.headers["X-Frame-Options"] == "DENY"
            assert "default-src 'none'" in response.headers["Content-Security-Policy"]
            assert response.headers["Cache-Control"] == "no-store"
            assert response.headers["Referrer-Policy"] == "no-referrer"
            assert response.headers["Strict-Transport-Security"].startswith("max-age=")

    def test_docs_habilitados_em_teste(self, client: TestClient) -> None:
        assert client.get("/docs").status_code == 200
        schema = client.get("/openapi.json").json()
        assert "/orders" in schema["paths"]

    def test_validacao_nao_ecoa_senha(self, client: TestClient) -> None:
        response = client.post(
            "/customers",
            json={
                "name": "Ana",
                "email": "email-invalido",
                "password": CUSTOMER_PASSWORD,
                "debug": True,
            },
        )
        assert response.status_code == 422
        assert CUSTOMER_PASSWORD not in response.text


class TestTransactions:
    def test_commit_falha_faz_rollback_do_pedido(self, client: TestClient, monkeypatch) -> None:
        token = ensure_customer(client)
        order = create_order(client, token)
        add_item(client, token, order["id"])

        real_commit = Session.commit
        fail = {"enabled": True}

        def flaky_commit(session: Session) -> None:
            if fail["enabled"]:
                raise RuntimeError("falha simulada de banco")
            return real_commit(session)

        monkeypatch.setattr(Session, "commit", flaky_commit)
        response = client.post(f"/orders/{order['id']}/confirm", headers=auth(token))
        fail["enabled"] = False

        assert response.status_code == 500
        body = response.json()
        assert body["type"].endswith("internal_error")
        assert body["request_id"] == response.headers["X-Request-ID"]
        assert "falha simulada" not in response.text
        assert "Traceback" not in response.text

        fetched = client.get(f"/orders/{order['id']}", headers=auth(token))
        assert fetched.status_code == 200
        assert fetched.json()["status"] == "draft"

    def test_erro_generico_nao_vaza_detalhe(self, client: TestClient, monkeypatch) -> None:
        token = ensure_customer(client)

        def boom(session: Session) -> None:
            raise RuntimeError("detalhe-interno-secreto")

        monkeypatch.setattr(Session, "commit", boom)
        response = client.post("/orders", headers=auth(token))
        assert response.status_code == 500
        assert "detalhe-interno-secreto" not in response.text
        assert "sqlalchemy" not in response.text.lower()
        assert response.json()["detail"] == "Erro interno. Informe o request_id ao suporte."


class TestRateLimit:
    def test_token_endpoint_retorna_429(self) -> None:
        settings = build_settings(
            auth_rate_limit_capacity=2,
            auth_rate_limit_refill_per_second=0.001,
        )
        from fastapi_clean_arch.composition import build_app

        with TestClient(build_app(settings)) as client:
            for _ in range(2):
                response = client.post(
                    "/auth/token",
                    json={"email": "ana@loja01.example", "password": CUSTOMER_PASSWORD},
                )
                assert response.status_code == 401
            limited = client.post(
                "/auth/token",
                json={"email": "ana@loja01.example", "password": CUSTOMER_PASSWORD},
            )
        assert limited.status_code == 429
        assert int(limited.headers["Retry-After"]) >= 1
        assert limited.json()["type"].endswith("rate_limited")
        assert limited.headers["X-Content-Type-Options"] == "nosniff"


class TestProduction:
    def test_docs_e_openapi_desabilitados(self) -> None:
        from fastapi_clean_arch.composition import build_app

        settings = build_settings(
            environment="production",
            jwt_secret=SecretStr("prod-secret-com-mais-de-32-caracteres-ok"),
        )
        with TestClient(build_app(settings)) as client:
            assert client.get("/docs").status_code == 404
            assert client.get("/openapi.json").status_code == 404
            assert client.get("/healthz").status_code == 200

    def test_debug_proibido_em_producao(self) -> None:
        with pytest.raises(ValueError):
            build_settings(environment="production", debug=True)

    def test_secret_placeholder_proibido_em_producao(self) -> None:
        with pytest.raises(ValueError):
            build_settings(
                environment="production",
                jwt_secret=SecretStr("dev-only-change-me-0000000000000000000000000000"),
            )
