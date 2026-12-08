from decimal import Decimal

import pytest

from fastapi_clean_arch.domain.errors import InvalidMoney
from fastapi_clean_arch.domain.money import Money


class TestMoney:
    def test_zero_e_centavos(self) -> None:
        assert Money.zero().cents == 0
        assert Money(1999).cents == 1999

    def test_from_reais_arredonda_half_up(self) -> None:
        assert Money.from_reais("19.999").cents == 2000
        assert Money.from_reais("0.005").cents == 1
        assert Money.from_reais(Decimal("123.45")).cents == 12345

    def test_rejeita_negativo(self) -> None:
        with pytest.raises(InvalidMoney):
            Money(-1)
        with pytest.raises(InvalidMoney):
            Money.from_reais("-0.01")

    def test_rejeita_tipo_invalido(self) -> None:
        with pytest.raises(InvalidMoney):
            Money(1.5)  # type: ignore[arg-type]
        with pytest.raises(InvalidMoney):
            Money(True)  # type: ignore[arg-type]
        with pytest.raises(InvalidMoney):
            Money.from_reais("abc")

    def test_rejeita_moeda_diferente(self) -> None:
        with pytest.raises(InvalidMoney):
            Money(10, "USD")
        with pytest.raises(InvalidMoney):
            Money(10).add(Money(10, "EUR"))

    def test_soma_subtracao_e_multiplicacao(self) -> None:
        assert Money(1000).add(Money(250)).cents == 1250
        assert Money(1000).subtract(Money(250)).cents == 750
        assert Money(1999).times(3).cents == 5997

    def test_subtracao_negativa(self) -> None:
        with pytest.raises(InvalidMoney):
            Money(100).subtract(Money(101))

    def test_multiplicacao_invalida(self) -> None:
        with pytest.raises(InvalidMoney):
            Money(100).times(-1)

    def test_formatacao_brasileira(self) -> None:
        assert Money(123456).reais == Decimal("1234.56")
        assert str(Money(123456)) == "R$ 1.234,56"
