"""Artigo 1 da série de OO: objeto, estado e encapsulamento.

Domínio: conta de pagamentos. A regra de negócio (invariante) é:
o saldo nunca fica abaixo de -limite, e valores são inteiros positivos em centavos.
"""
from __future__ import annotations

from dataclasses import dataclass


class InvalidAmount(ValueError):
    pass


class InsufficientFunds(Exception):
    pass


class ClosedAccount(Exception):
    pass


# 1. O saco de campos: qualquer código altera o estado e nada protege a regra.
class BagAccount:
    def __init__(self, owner: str, balance: int = 0, limit: int = 0) -> None:
        self.owner = owner
        self.balance = balance
        self.limit = limit
        self.closed = False
        self.history: list[int] = []


# 2. Getter e setter sem regra: parece encapsulamento, mas é o mesmo saco.
class GetSetAccount:
    def __init__(self, owner: str, balance: int = 0, limit: int = 0) -> None:
        self._owner = owner
        self._balance = balance
        self._limit = limit

    def get_balance(self) -> int:
        return self._balance

    def set_balance(self, value: int) -> None:
        self._balance = value


# 3. Encapsulamento de verdade: o estado só muda por operações que guardam a regra.
class Account:
    def __init__(self, owner: str, limit: int = 0) -> None:
        if limit < 0:
            raise InvalidAmount("limit must be >= 0")
        self._owner = owner
        self._balance = 0
        self._limit = limit
        self._closed = False
        self._history: list[int] = []

    @property
    def balance(self) -> int:
        return self._balance

    @property
    def owner(self) -> str:
        return self._owner

    @property
    def history(self) -> tuple[int, ...]:
        return tuple(self._history)  # cópia: quem lê não altera o interno

    def history_iter(self):
        return iter(self._history)  # sem cópia, mas expõe um iterador sobre o interno

    def _check(self, amount: int) -> None:
        if self._closed:
            raise ClosedAccount(self._owner)
        if not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0:
            raise InvalidAmount(f"amount must be a positive int, got {amount!r}")

    def deposit(self, amount: int) -> None:
        self._check(amount)
        self._balance += amount
        self._history.append(amount)

    def withdraw(self, amount: int) -> None:
        self._check(amount)
        if self._balance - amount < -self._limit:
            raise InsufficientFunds(f"balance {self._balance}, limit {self._limit}, asked {amount}")
        self._balance -= amount
        self._history.append(-amount)

    def close(self) -> None:
        if self._balance < 0:
            raise InsufficientFunds("cannot close an account in debt")
        self._closed = True


# 4. Variantes só para medir memória e acesso (mesmos campos).
class DictPoint:
    def __init__(self, owner: str, balance: int, limit: int, closed: bool) -> None:
        self.owner, self.balance, self.limit, self.closed = owner, balance, limit, closed


class SlotsPoint:
    __slots__ = ("owner", "balance", "limit", "closed")

    def __init__(self, owner: str, balance: int, limit: int, closed: bool) -> None:
        self.owner, self.balance, self.limit, self.closed = owner, balance, limit, closed


@dataclass(slots=True)
class DataclassSlotsPoint:
    owner: str
    balance: int
    limit: int
    closed: bool


@dataclass(frozen=True, slots=True)
class FrozenPoint:
    owner: str
    balance: int
    limit: int
    closed: bool


class PropertyPoint:
    """Mesmo dado de DictPoint, lido por property."""

    def __init__(self, balance: int) -> None:
        self._balance = balance

    @property
    def balance(self) -> int:
        return self._balance


class PlainPoint:
    def __init__(self, balance: int) -> None:
        self.balance = balance
