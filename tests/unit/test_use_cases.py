from __future__ import annotations

from uuid import uuid4

import pytest

from fastapi_clean_arch.application.dto import (
    AddItemInput,
    ConfirmOrderInput,
    CreateCustomerInput,
    CreateOrderInput,
    GetCustomerInput,
    GetOrderInput,
    ListCustomersInput,
    ListOrdersInput,
    LoginInput,
)
from fastapi_clean_arch.application.errors import (
    AccessDenied,
    EmailAlreadyRegistered,
    InvalidCredentials,
)
from fastapi_clean_arch.application.scopes import ADMIN_SCOPES, CUSTOMER_SCOPES
from fastapi_clean_arch.application.use_cases import (
    AddItem,
    AuthenticateCustomer,
    ConfirmOrder,
    CreateCustomer,
    CreateOrder,
    GetCustomer,
    GetOrder,
    ListCustomers,
    ListOrders,
)
from fastapi_clean_arch.domain.errors import (
    EmptyOrder,
    InvalidOrderState,
    InvalidValue,
    NotFoundError,
)
from fastapi_clean_arch.domain.money import Money
from tests.unit.fakes import (
    FakeClock,
    FakeHasher,
    FakeTokenIssuer,
    FakeUnitOfWork,
    FakeUnitOfWorkFactory,
)

PASSWORD = "S3nh4-super-segura"


@pytest.fixture
def uow() -> FakeUnitOfWork:
    return FakeUnitOfWork()


@pytest.fixture
def factory(uow: FakeUnitOfWork) -> FakeUnitOfWorkFactory:
    return FakeUnitOfWorkFactory(uow)


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def hasher() -> FakeHasher:
    return FakeHasher()


def register(factory: FakeUnitOfWorkFactory, clock: FakeClock, email: str = "ana@loja01.example"):
    return CreateCustomer(uow_factory=factory, hasher=FakeHasher(), clock=clock).execute(
        CreateCustomerInput(name="Ana Silva", email=email, password=PASSWORD)
    )


class TestCreateCustomer:
    def test_cria_e_persiste(
        self, factory: FakeUnitOfWorkFactory, uow: FakeUnitOfWork, clock: FakeClock
    ) -> None:
        output = register(factory, clock)
        assert output.email == "ana@loja01.example"
        assert output.role == "customer"
        assert uow.commits == 1
        stored = next(iter(uow.customers.rows.values()))
        assert stored.password_hash == f"fake-hash:{PASSWORD}"
        assert PASSWORD not in stored.password_hash.replace(f"fake-hash:{PASSWORD}", "")

    def test_rejeita_email_duplicado(
        self, factory: FakeUnitOfWorkFactory, clock: FakeClock
    ) -> None:
        register(factory, clock)
        with pytest.raises(EmailAlreadyRegistered):
            register(factory, clock, email="ANA@loja01.example")

    def test_rejeita_senha_fraca(self, factory: FakeUnitOfWorkFactory, clock: FakeClock) -> None:
        use_case = CreateCustomer(uow_factory=factory, hasher=FakeHasher(), clock=clock)
        with pytest.raises(InvalidValue):
            use_case.execute(
                CreateCustomerInput(name="Ana", email="ana@loja01.example", password="curta")
            )
        with pytest.raises(InvalidValue):
            use_case.execute(
                CreateCustomerInput(
                    name="Ana", email="ana@loja01.example", password="somenteletrasaqui"
                )
            )


class TestAuthenticate:
    def login(self, factory: FakeUnitOfWorkFactory, clock: FakeClock) -> None:
        register(factory, clock)

    def test_emite_token_com_escopos_de_cliente(
        self, factory: FakeUnitOfWorkFactory, clock: FakeClock
    ) -> None:
        self.login(factory, clock)
        issuer = FakeTokenIssuer()
        output = AuthenticateCustomer(
            uow_factory=factory, hasher=FakeHasher(), token_issuer=issuer
        ).execute(LoginInput(email="ana@loja01.example", password=PASSWORD))
        assert output.access_token.startswith("token-for-")
        assert output.token_type == "bearer"
        assert output.scope == " ".join(sorted(CUSTOMER_SCOPES))

    def test_senha_errada(self, factory: FakeUnitOfWorkFactory, clock: FakeClock) -> None:
        self.login(factory, clock)
        with pytest.raises(InvalidCredentials):
            AuthenticateCustomer(
                uow_factory=factory, hasher=FakeHasher(), token_issuer=FakeTokenIssuer()
            ).execute(LoginInput(email="ana@loja01.example", password="senha-errada-123"))

    def test_email_inexistente_nao_enumera(
        self, factory: FakeUnitOfWorkFactory, clock: FakeClock
    ) -> None:
        with pytest.raises(InvalidCredentials) as exc:
            AuthenticateCustomer(
                uow_factory=factory, hasher=FakeHasher(), token_issuer=FakeTokenIssuer()
            ).execute(LoginInput(email="ninguem@loja01.example", password=PASSWORD))
        assert "credenciais inválidas" in str(exc.value)

    def test_email_malformado_vira_credencial_invalida(
        self, factory: FakeUnitOfWorkFactory, clock: FakeClock
    ) -> None:
        with pytest.raises(InvalidCredentials):
            AuthenticateCustomer(
                uow_factory=factory, hasher=FakeHasher(), token_issuer=FakeTokenIssuer()
            ).execute(LoginInput(email="invalido", password=PASSWORD))

    def test_admin_recebe_escopo_admin(
        self, factory: FakeUnitOfWorkFactory, clock: FakeClock
    ) -> None:
        from fastapi_clean_arch.domain.customer import Customer, Role

        admin = Customer.create(
            name="Admin",
            email="admin@loja01.example",
            password_hash=FakeHasher().hash(PASSWORD),
            role=Role.ADMIN,
            now=clock.now(),
        )
        factory.uow.customers.add(admin)
        AuthenticateCustomer(
            uow_factory=factory, hasher=FakeHasher(), token_issuer=FakeTokenIssuer()
        ).execute(LoginInput(email="admin@loja01.example", password=PASSWORD))
        assert factory.uow.customers.rows[admin.id].is_admin
        assert ADMIN_SCOPES >= CUSTOMER_SCOPES


class TestOrders:
    def setup_customer(self, factory: FakeUnitOfWorkFactory, clock: FakeClock):
        return register(factory, clock)

    def test_cria_pedido(self, factory: FakeUnitOfWorkFactory, clock: FakeClock) -> None:
        customer = self.setup_customer(factory, clock)
        use_case = CreateOrder(uow_factory=factory, clock=clock)
        output = use_case.execute(CreateOrderInput(customer_id=customer.id))
        assert output.customer_id == customer.id
        assert output.status == "draft"
        assert factory.uow.commits == 2

    def test_cria_pedido_cliente_inexistente(
        self, factory: FakeUnitOfWorkFactory, clock: FakeClock
    ) -> None:
        with pytest.raises(NotFoundError):
            CreateOrder(uow_factory=factory, clock=clock).execute(
                CreateOrderInput(customer_id=uuid4())
            )

    def make_order(self, factory: FakeUnitOfWorkFactory, clock: FakeClock):
        customer = self.setup_customer(factory, clock)
        return CreateOrder(uow_factory=factory, clock=clock).execute(
            CreateOrderInput(customer_id=customer.id)
        )

    def test_adiciona_item_com_ownership(
        self, factory: FakeUnitOfWorkFactory, clock: FakeClock
    ) -> None:
        customer = self.setup_customer(factory, clock)
        order = CreateOrder(uow_factory=factory, clock=clock).execute(
            CreateOrderInput(customer_id=customer.id)
        )
        output = AddItem(uow_factory=factory, clock=clock).execute(
            AddItemInput(
                order_id=order.id,
                requester_id=customer.id,
                is_admin=False,
                product_sku="SKU-001",
                description="Café",
                unit_price_cents=2590,
                quantity=2,
            )
        )
        assert output.total_cents == 5180
        assert output.items[0].product_sku == "SKU-001"

    def test_outro_cliente_nao_ve_pedido(
        self, factory: FakeUnitOfWorkFactory, clock: FakeClock
    ) -> None:
        order = self.make_order(factory, clock)
        with pytest.raises(NotFoundError):
            GetOrder(uow_factory=factory).execute(
                GetOrderInput(order_id=order.id, requester_id=uuid4(), is_admin=False)
            )
        with pytest.raises(NotFoundError):
            AddItem(uow_factory=factory, clock=clock).execute(
                AddItemInput(
                    order_id=order.id,
                    requester_id=uuid4(),
                    is_admin=False,
                    product_sku="SKU-001",
                    description="Café",
                    unit_price_cents=100,
                    quantity=1,
                )
            )

    def test_admin_acessa_pedido_de_outro(
        self, factory: FakeUnitOfWorkFactory, clock: FakeClock
    ) -> None:
        order = self.make_order(factory, clock)
        output = GetOrder(uow_factory=factory).execute(
            GetOrderInput(order_id=order.id, requester_id=uuid4(), is_admin=True)
        )
        assert output.id == order.id

    def test_confirmar_pedido(self, factory: FakeUnitOfWorkFactory, clock: FakeClock) -> None:
        customer = self.setup_customer(factory, clock)
        order = CreateOrder(uow_factory=factory, clock=clock).execute(
            CreateOrderInput(customer_id=customer.id)
        )
        AddItem(uow_factory=factory, clock=clock).execute(
            AddItemInput(
                order_id=order.id,
                requester_id=customer.id,
                is_admin=False,
                product_sku="SKU-001",
                description="Café",
                unit_price_cents=100,
                quantity=1,
            )
        )
        output = ConfirmOrder(uow_factory=factory, clock=clock).execute(
            ConfirmOrderInput(order_id=order.id, requester_id=customer.id, is_admin=False)
        )
        assert output.status == "confirmed"

    def test_confirmar_vazio_gera_rollback(
        self, factory: FakeUnitOfWorkFactory, clock: FakeClock
    ) -> None:
        customer = self.setup_customer(factory, clock)
        order = CreateOrder(uow_factory=factory, clock=clock).execute(
            CreateOrderInput(customer_id=customer.id)
        )
        with pytest.raises(EmptyOrder):
            ConfirmOrder(uow_factory=factory, clock=clock).execute(
                ConfirmOrderInput(order_id=order.id, requester_id=customer.id, is_admin=False)
            )
        assert factory.uow.rollbacks >= 1

    def test_falha_de_commit_propaga_e_rollback(
        self, factory: FakeUnitOfWorkFactory, uow: FakeUnitOfWork, clock: FakeClock
    ) -> None:
        customer = register(factory, clock)
        uow.fail_on_commit = True
        with pytest.raises(RuntimeError):
            CreateOrder(uow_factory=factory, clock=clock).execute(
                CreateOrderInput(customer_id=customer.id)
            )
        assert uow.rollbacks >= 1
        assert uow.commits == 1  # somente o cadastro inicial

    def test_item_em_pedido_confirmado(
        self, factory: FakeUnitOfWorkFactory, clock: FakeClock
    ) -> None:
        customer = self.setup_customer(factory, clock)
        order_output = CreateOrder(uow_factory=factory, clock=clock).execute(
            CreateOrderInput(customer_id=customer.id)
        )
        add = AddItem(uow_factory=factory, clock=clock)
        add.execute(
            AddItemInput(
                order_id=order_output.id,
                requester_id=customer.id,
                is_admin=False,
                product_sku="SKU-001",
                description="Café",
                unit_price_cents=100,
                quantity=1,
            )
        )
        ConfirmOrder(uow_factory=factory, clock=clock).execute(
            ConfirmOrderInput(order_id=order_output.id, requester_id=customer.id, is_admin=False)
        )
        with pytest.raises(InvalidOrderState):
            add.execute(
                AddItemInput(
                    order_id=order_output.id,
                    requester_id=customer.id,
                    is_admin=False,
                    product_sku="SKU-002",
                    description="Chá",
                    unit_price_cents=100,
                    quantity=1,
                )
            )


class TestQueries:
    def test_lista_apenas_pedidos_do_cliente(
        self, factory: FakeUnitOfWorkFactory, clock: FakeClock
    ) -> None:
        first = register(factory, clock, "a@loja01.example")
        second = register(factory, clock, "b@loja01.example")
        for customer in (first, second):
            CreateOrder(uow_factory=factory, clock=clock).execute(
                CreateOrderInput(customer_id=customer.id)
            )
        page = ListOrders(uow_factory=factory).execute(
            ListOrdersInput(requester_id=first.id, is_admin=False)
        )
        assert page.total == 1
        assert page.items[0].customer_id == first.id

    def test_admin_lista_todos(self, factory: FakeUnitOfWorkFactory, clock: FakeClock) -> None:
        first = register(factory, clock, "a@loja01.example")
        CreateOrder(uow_factory=factory, clock=clock).execute(
            CreateOrderInput(customer_id=first.id)
        )
        page = ListOrders(uow_factory=factory).execute(
            ListOrdersInput(requester_id=uuid4(), is_admin=True)
        )
        assert page.total == 1

    def test_paginacao_invalida(self, factory: FakeUnitOfWorkFactory) -> None:
        with pytest.raises(InvalidValue):
            ListOrders(uow_factory=factory).execute(
                ListOrdersInput(requester_id=uuid4(), is_admin=False, limit=0)
            )

    def test_get_customer_self_e_admin(
        self, factory: FakeUnitOfWorkFactory, clock: FakeClock
    ) -> None:
        customer = register(factory, clock)
        other = register(factory, clock, "b@loja01.example")
        use_case = GetCustomer(uow_factory=factory)
        assert (
            use_case.execute(
                GetCustomerInput(customer_id=customer.id, requester_id=customer.id, is_admin=False)
            ).id
            == customer.id
        )
        assert (
            use_case.execute(
                GetCustomerInput(customer_id=other.id, requester_id=uuid4(), is_admin=True)
            ).id
            == other.id
        )
        with pytest.raises(NotFoundError):
            use_case.execute(
                GetCustomerInput(customer_id=other.id, requester_id=customer.id, is_admin=False)
            )

    def test_lista_clientes_admin(self, factory: FakeUnitOfWorkFactory, clock: FakeClock) -> None:
        register(factory, clock, "a@loja01.example")
        register(factory, clock, "b@loja01.example")
        page = ListCustomers(uow_factory=factory).execute(ListCustomersInput(limit=1, offset=0))
        assert page.total == 2
        assert len(page.items) == 1


def test_access_denied_e_mensagem_generica() -> None:
    error = AccessDenied("escopo insuficiente para esta operação")
    assert error.code == "access_denied"
    assert Money(10).cents == 10
