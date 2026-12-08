"""Value object monetário.

Valores são guardados em centavos inteiros para eliminar erro de ponto
flutuante. A moeda do domínio é fixa em BRL; multimoeda exigiria um agregado
próprio e troca de câmbio, fora do escopo deste repositório.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from fastapi_clean_arch.domain.errors import InvalidMoney

_CENT = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class Money:
    """Quantia monetária imutável, sempre não negativa, em centavos."""

    cents: int
    currency: str = "BRL"

    def __post_init__(self) -> None:
        if isinstance(self.cents, bool) or not isinstance(self.cents, int):
            raise InvalidMoney("centavos devem ser um inteiro")
        if self.cents < 0:
            raise InvalidMoney("valor monetário não pode ser negativo")
        if self.currency != "BRL":
            raise InvalidMoney("apenas BRL é suportado neste domínio")

    @classmethod
    def zero(cls) -> Money:
        return cls(0)

    @classmethod
    def from_reais(cls, value: str | int | Decimal) -> Money:
        """Converte reais (ex.: ``"19.99"``) em centavos com arredondamento half-up."""
        try:
            amount = Decimal(str(value))
        except Exception as exc:  # Decimal lança InvalidOperation, entre outras
            raise InvalidMoney("valor monetário inválido") from exc
        if not amount.is_finite():
            raise InvalidMoney("valor monetário inválido")
        if amount < 0:
            raise InvalidMoney("valor monetário não pode ser negativo")
        quantized = amount.quantize(_CENT, rounding=ROUND_HALF_UP)
        return cls(int(quantized * 100))

    def add(self, other: Money) -> Money:
        self._same_currency(other)
        return Money(self.cents + other.cents, self.currency)

    def subtract(self, other: Money) -> Money:
        self._same_currency(other)
        if other.cents > self.cents:
            raise InvalidMoney("subtração resultaria em valor negativo")
        return Money(self.cents - other.cents, self.currency)

    def times(self, quantity: int) -> Money:
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 0:
            raise InvalidMoney("quantidade inválida para multiplicação monetária")
        return Money(self.cents * quantity, self.currency)

    @property
    def reais(self) -> Decimal:
        return (Decimal(self.cents) / 100).quantize(_CENT)

    def _same_currency(self, other: Money) -> None:
        if self.currency != other.currency:
            raise InvalidMoney("moedas diferentes não podem ser combinadas")

    def __str__(self) -> str:
        formatted = f"{self.reais:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        return f"R$ {formatted}"
