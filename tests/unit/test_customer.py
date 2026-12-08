from datetime import UTC, datetime

import pytest

from fastapi_clean_arch.domain.customer import Customer, Email, Role
from fastapi_clean_arch.domain.errors import InvalidEmail, InvalidValue


class TestEmail:
    def test_normaliza(self) -> None:
        assert Email("  Ana.Silva@Loja01.Example ").value == "ana.silva@loja01.example"

    @pytest.mark.parametrize("valor", ["sem-arroba", "a@b", "a@@b.com", "a@b.c", "@b.com"])
    def test_rejeita_invalido(self, valor: str) -> None:
        with pytest.raises(InvalidEmail):
            Email(valor)

    def test_rejeita_longo(self) -> None:
        with pytest.raises(InvalidEmail):
            Email("a" * 250 + "@b.com")


class TestCustomer:
    def test_create_normaliza_nome_e_papel(self) -> None:
        customer = Customer.create(
            name="  Ana   Silva ",
            email="ana@loja01.example",
            password_hash="hash",
            now=datetime(2026, 1, 1, tzinfo=UTC),
        )
        assert customer.name == "Ana Silva"
        assert customer.role is Role.CUSTOMER
        assert customer.is_admin is False

    def test_admin(self) -> None:
        customer = Customer.create(
            name="Admin",
            email="admin@loja01.example",
            password_hash="hash",
            role=Role.ADMIN,
            now=datetime(2026, 1, 1, tzinfo=UTC),
        )
        assert customer.is_admin is True

    def test_rejeita_nome_curto(self) -> None:
        with pytest.raises(InvalidValue):
            Customer.create(
                name="A",
                email="a@loja01.example",
                password_hash="hash",
                now=datetime(2026, 1, 1, tzinfo=UTC),
            )

    def test_rejeita_hash_vazio(self) -> None:
        with pytest.raises(InvalidValue):
            Customer.create(
                name="Ana",
                email="a@loja01.example",
                password_hash="",
                now=datetime(2026, 1, 1, tzinfo=UTC),
            )

    def test_rejeita_data_sem_timezone(self) -> None:
        with pytest.raises(InvalidValue):
            Customer.create(
                name="Ana",
                email="a@loja01.example",
                password_hash="hash",
                now=datetime(2026, 1, 1),
            )
