from __future__ import annotations

import jwt
from fastapi.testclient import TestClient

from tests.integration.helpers import (
    ADMIN_EMAIL,
    CUSTOMER_PASSWORD,
    JWT_AUDIENCE,
    JWT_ISSUER,
    JWT_SECRET,
    access_token,
    auth,
    ensure_customer,
    forged_token,
    login_response,
    register,
)


class TestAuth:
    def test_endpoint_protegido_sem_token(self, client: TestClient) -> None:
        response = client.get("/orders")
        assert response.status_code == 401
        assert response.headers["content-type"].startswith("application/problem+json")
        assert response.headers["WWW-Authenticate"].startswith("Bearer")
        body = response.json()
        assert body["status"] == 401
        assert body["request_id"] == response.headers["X-Request-ID"]
        assert body["type"].startswith("https://api.loja01.example/problems/")

    def test_login_com_sucesso_emite_jwt(self, client: TestClient) -> None:
        register(client)
        response = login_response(client, "ana@loja01.example", CUSTOMER_PASSWORD)
        assert response.status_code == 200
        body = response.json()
        assert body["token_type"] == "bearer"
        assert body["expires_in"] == 900
        assert "orders:read" in body["scope"]
        claims = jwt.decode(
            body["access_token"],
            JWT_SECRET,
            algorithms=["HS256"],
            audience=JWT_AUDIENCE,
            issuer=JWT_ISSUER,
        )
        assert claims["jti"]
        assert claims["iss"] == JWT_ISSUER

    def test_credenciais_invalidas_nao_enumera(self, client: TestClient) -> None:
        register(client)
        wrong_password = login_response(client, "ana@loja01.example", "Senha-errada-123")
        unknown_email = login_response(client, "ninguem@loja01.example", CUSTOMER_PASSWORD)
        assert wrong_password.status_code == 401
        assert unknown_email.status_code == 401
        assert wrong_password.json()["detail"] == unknown_email.json()["detail"]
        assert "ana" not in wrong_password.text

    def test_token_expirado(self, client: TestClient) -> None:
        token = forged_token(exp_delta_seconds=-60)
        response = client.get("/orders", headers=auth(token))
        assert response.status_code == 401
        assert response.json()["type"].endswith("invalid_token")

    def test_audience_errada(self, client: TestClient) -> None:
        response = client.get("/orders", headers=auth(forged_token(audience="outra-api")))
        assert response.status_code == 401

    def test_issuer_errado(self, client: TestClient) -> None:
        response = client.get("/orders", headers=auth(forged_token(issuer="https://outro.example")))
        assert response.status_code == 401

    def test_alg_none_rejeitado(self, client: TestClient) -> None:
        response = client.get("/orders", headers=auth(forged_token(algorithm="none")))
        assert response.status_code == 401

    def test_segredo_errado(self, client: TestClient) -> None:
        token = forged_token(secret="outro-segredo-com-mais-de-32-caracteres")
        response = client.get("/orders", headers=auth(token))
        assert response.status_code == 401

    def test_tipo_de_token_errado(self, client: TestClient) -> None:
        response = client.get("/orders", headers=auth(forged_token(token_type="refresh")))
        assert response.status_code == 401

    def test_token_sem_escopo_recebe_403(self, client: TestClient) -> None:
        token = forged_token(scopes=("customers:read",))
        response = client.post("/orders", headers=auth(token))
        assert response.status_code == 403
        assert response.json()["status"] == 403

    def test_escopo_admin_obrigatorio(self, client: TestClient) -> None:
        customer_token = ensure_customer(client)
        response = client.get("/customers", headers=auth(customer_token))
        assert response.status_code == 403

        admin_token = access_token(client, ADMIN_EMAIL)
        response = client.get("/customers", headers=auth(admin_token))
        assert response.status_code == 200
        assert response.json()["total"] >= 2

    def test_schema_strict_do_token(self, client: TestClient) -> None:
        response = client.post(
            "/auth/token",
            json={
                "email": "ana@loja01.example",
                "password": CUSTOMER_PASSWORD,
                "admin": True,
            },
        )
        assert response.status_code == 422
        assert response.json()["errors"][0]["field"] == "admin"
