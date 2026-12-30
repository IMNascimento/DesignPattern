"""Artigo 7 da série de OO: valor, entidade e igualdade."""
from __future__ import annotations

from dataclasses import dataclass, replace


class CurrencyMismatch(ValueError):
    pass


# ---- Valor: igual quando os campos são iguais; imutável ---------------------------
@dataclass(frozen=True, slots=True)
class Money:
    cents: int
    currency: str = "BRL"

    def __post_init__(self) -> None:
        if not isinstance(self.cents, int) or isinstance(self.cents, bool):
            raise TypeError("cents must be an int")
        if len(self.currency) != 3:
            raise ValueError("currency must be a 3-letter code")

    def __add__(self, other: Money):
        if not isinstance(other, Money):
            return NotImplemented
        if other.currency != self.currency:
            raise CurrencyMismatch(f"{self.currency} + {other.currency}")
        return Money(self.cents + other.cents, self.currency)

    def times(self, k: int) -> Money:
        return Money(self.cents * k, self.currency)

    def with_cents(self, cents: int) -> Money:
        return replace(self, cents=cents)


# float para dinheiro: o erro clássico
@dataclass(frozen=True)
class FloatMoney:
    amount: float


# ---- Valor mutável: três jeitos de errar -------------------------------------------
@dataclass
class MutableMoney:
    """eq=True sem frozen: o dataclass desliga o __hash__."""
    cents: int


class FieldHashMoney:
    """Hash calculado dos campos, mas os campos mudam: o objeto 'se perde' no set."""

    def __init__(self, cents: int) -> None:
        self.cents = cents

    def __eq__(self, other):
        return isinstance(other, FieldHashMoney) and self.cents == other.cents

    def __hash__(self):
        return hash(self.cents)


class InconsistentMoney:
    """__eq__ por valor, __hash__ por identidade: viola a regra a == b => hash(a) == hash(b)."""

    def __init__(self, cents: int) -> None:
        self.cents = cents

    def __eq__(self, other):
        return isinstance(other, InconsistentMoney) and self.cents == other.cents

    def __hash__(self):
        return id(self)


class EqOnly:
    """Só __eq__: em Python 3, __hash__ vira None e o objeto não entra em set nem dict."""

    def __init__(self, v: int) -> None:
        self.v = v

    def __eq__(self, other):
        return isinstance(other, EqOnly) and self.v == other.v


# ---- Entidade: igual quando a identidade é igual; o estado muda -----------------------
class Order:
    def __init__(self, order_id: int, status: str = "new") -> None:
        self.id = order_id
        self.status = status
        self.items: list[Money] = []

    def add(self, price: Money) -> None:
        self.items.append(price)

    def total(self) -> Money:
        if not self.items:
            return Money(0)
        t = self.items[0]
        for m in self.items[1:]:
            t = t + m
        return t

    def __eq__(self, other):
        return type(other) is type(self) and self.id == other.id

    def __hash__(self):
        return hash((type(self).__name__, self.id))
