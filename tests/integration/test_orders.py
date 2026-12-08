from __future__ import annotations

from fastapi.testclient import TestClient

from tests.integration.helpers import (
    ADMIN_EMAIL,
    access_token,
    add_item,
    auth,
    create_order,
    ensure_customer,
    forged_token,
    register,
)


class TestOrders:
    def test_fluxo_feliz_criar_adicionar_confirmar(self, client: TestClient) -> None:
        token = ensure_customer(client)
        order = create_order(client, token)
        assert order["status"] == "draft"

        response = add_item(client, token, order["id"], quantity=2, unit_price_cents=2590)
        assert response.status_code == 201
        body = response.json()
        assert body["total_cents"] == 5180
        assert body["items"][0]["subtotal_cents"] == 5180

        confirmed = client.post(f"/orders/{order['id']}/confirm", headers=auth(token))
        assert confirmed.status_code == 200
        assert confirmed.json()["status"] == "confirmed"

        fetched = client.get(f"/orders/{order['id']}", headers=auth(token))
        assert fetched.status_code == 200
        assert fetched.json()["status"] == "confirmed"

    def test_pedido_vazio_nao_confirma(self, client: TestClient) -> None:
        token = ensure_customer(client)
        order = create_order(client, token)
        response = client.post(f"/orders/{order['id']}/confirm", headers=auth(token))
        assert response.status_code == 409
        assert response.json()["type"].endswith("empty_order")

    def test_item_duplicado_409(self, client: TestClient) -> None:
        token = ensure_customer(client)
        order = create_order(client, token)
        assert add_item(client, token, order["id"], sku="SKU-ABC").status_code == 201
        response = add_item(client, token, order["id"], sku="sku-abc")
        assert response.status_code == 409
        assert response.json()["type"].endswith("duplicate_item")

    def test_item_apos_confirmar_409(self, client: TestClient) -> None:
        token = ensure_customer(client)
        order = create_order(client, token)
        add_item(client, token, order["id"])
        client.post(f"/orders/{order['id']}/confirm", headers=auth(token))
        response = add_item(client, token, order["id"], sku="SKU-002")
        assert response.status_code == 409
        assert response.json()["type"].endswith("invalid_order_state")

    def test_ownership_get_e_add(self, client: TestClient) -> None:
        ana = ensure_customer(client, "ana@loja01.example")
        bruno = ensure_customer(client, "bruno@loja01.example")
        order = create_order(client, ana)

        assert client.get(f"/orders/{order['id']}", headers=auth(bruno)).status_code == 404
        assert add_item(client, bruno, order["id"]).status_code == 404
        assert client.post(f"/orders/{order['id']}/confirm", headers=auth(bruno)).status_code == 404

    def test_admin_acessa_qualquer_pedido(self, client: TestClient) -> None:
        ana = ensure_customer(client)
        order = create_order(client, ana)
        admin = access_token(client, ADMIN_EMAIL)
        assert client.get(f"/orders/{order['id']}", headers=auth(admin)).status_code == 200

    def test_lista_so_pedidos_proprios(self, client: TestClient) -> None:
        ana = ensure_customer(client, "ana@loja01.example")
        bruno = ensure_customer(client, "bruno@loja01.example")
        create_order(client, ana)
        create_order(client, bruno)

        page = client.get("/orders", headers=auth(ana)).json()
        assert page["total"] == 1
        ana_id = client.get("/customers/me", headers=auth(ana)).json()["id"]
        assert page["items"][0]["customer_id"] == ana_id

        admin_page = client.get("/orders", headers=auth(access_token(client, ADMIN_EMAIL))).json()
        assert admin_page["total"] == 2

    def test_validacao_de_item(self, client: TestClient) -> None:
        token = ensure_customer(client)
        order = create_order(client, token)
        base = {
            "product_sku": "SKU-001",
            "description": "Café",
            "unit_price_cents": 100,
            "quantity": 1,
        }
        for invalid in (
            {**base, "quantity": 0},
            {**base, "quantity": 100},
            {**base, "unit_price_cents": 0},
            {**base, "product_sku": "!!"},
            {**base, "extra": "campo"},
        ):
            response = client.post(
                f"/orders/{order['id']}/items", headers=auth(token), json=invalid
            )
            assert response.status_code == 422, invalid

    def test_pedido_inexistente_404(self, client: TestClient) -> None:
        token = ensure_customer(client)
        response = client.get("/orders/00000000-0000-0000-0000-000000000000", headers=auth(token))
        assert response.status_code == 404

    def test_sem_escopo_write_403(self, client: TestClient) -> None:
        token = forged_token(scopes=("orders:read",))
        response = client.post("/orders", headers=auth(token))
        assert response.status_code == 403

    def test_idempotencia_nao_e_o_foco_mas_criacao_duplica(self, client: TestClient) -> None:
        # Documenta o comportamento atual: sem chave de idempotência, dois POSTs
        # geram dois pedidos distintos.
        token = ensure_customer(client)
        first = create_order(client, token)
        second = create_order(client, token)
        assert first["id"] != second["id"]

    def test_cliente_sem_pedidos_lista_vazia(self, client: TestClient) -> None:
        token = ensure_customer(client)
        page = client.get("/orders", headers=auth(token)).json()
        assert page == {"items": [], "total": 0, "limit": 20, "offset": 0}

    def test_outro_cliente_nao_enumera(self, client: TestClient) -> None:
        ana = ensure_customer(client, "ana@loja01.example")
        order = create_order(client, ana)
        register(client, email="c@loja01.example")
        carla = access_token(client, "c@loja01.example")
        response = client.get(f"/orders/{order['id']}", headers=auth(carla))
        assert response.status_code == 404
        assert "ana" not in response.text
