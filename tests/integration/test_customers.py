from __future__ import annotations

from fastapi.testclient import TestClient

from tests.integration.helpers import (
    ADMIN_EMAIL,
    CUSTOMER_PASSWORD,
    access_token,
    auth,
    ensure_customer,
    register,
)


class TestCustomers:
    def test_cadastro_retorna_201_sem_hash(self, client: TestClient) -> None:
        response = register(client, email="nova@loja01.example")
        assert response.status_code == 201
        body = response.json()
        assert body["email"] == "nova@loja01.example"
        assert body["role"] == "customer"
        assert "password" not in body
        assert "password_hash" not in body
        assert response.headers["Location"] == f"/customers/{body['id']}"

    def test_email_duplicado_case_insensitive(self, client: TestClient) -> None:
        register(client, email="Ana@Loja01.Example")
        response = register(client, email="ana@loja01.example")
        assert response.status_code == 409
        assert response.json()["type"].endswith("email_already_registered")

    def test_email_invalido_422(self, client: TestClient) -> None:
        response = register(client, email="nao-e-email")
        assert response.status_code == 422
        assert response.json()["detail"] == ("Requisição inválida. Verifique os campos informados.")

    def test_senha_fraca_422(self, client: TestClient) -> None:
        response = register(client, password="curta1")
        assert response.status_code == 422

    def test_campo_extra_422(self, client: TestClient) -> None:
        response = client.post(
            "/customers",
            json={
                "name": "Ana Silva",
                "email": "ana@loja01.example",
                "password": CUSTOMER_PASSWORD,
                "role": "admin",
            },
        )
        assert response.status_code == 422
        body = response.json()
        assert body["errors"][0]["field"] == "role"

    def test_me_retorna_perfil(self, client: TestClient) -> None:
        token = ensure_customer(client)
        response = client.get("/customers/me", headers=auth(token))
        assert response.status_code == 200
        assert response.json()["email"] == "ana@loja01.example"

    def test_cliente_nao_ve_outro_cliente(self, client: TestClient) -> None:
        token = ensure_customer(client)
        register(client, email="b@loja01.example")
        admin = access_token(client, ADMIN_EMAIL)
        other_id = client.get(
            "/customers/me", headers=auth(access_token(client, "b@loja01.example"))
        ).json()["id"]
        assert other_id
        response = client.get(f"/customers/{other_id}", headers=auth(token))
        assert response.status_code == 404
        admin_response = client.get(f"/customers/{other_id}", headers=auth(admin))
        assert admin_response.status_code == 200

    def test_paginacao_admin(self, client: TestClient) -> None:
        ensure_customer(client)
        admin = access_token(client, ADMIN_EMAIL)
        response = client.get("/customers?limit=1&offset=0", headers=auth(admin))
        assert response.status_code == 200
        body = response.json()
        assert body["limit"] == 1
        assert body["total"] >= 2
        assert len(body["items"]) == 1

    def test_paginacao_limite_maximo(self, client: TestClient) -> None:
        admin = access_token(client, ADMIN_EMAIL)
        response = client.get("/customers?limit=101", headers=auth(admin))
        assert response.status_code == 422

    def test_customer_id_invalido(self, client: TestClient) -> None:
        token = ensure_customer(client)
        response = client.get("/customers/nao-uuid", headers=auth(token))
        assert response.status_code == 422
