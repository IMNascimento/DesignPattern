"""Artigo 5 da série de OO: polimorfismo (subtipo, paramétrico e ad hoc) e Liskov."""
from __future__ import annotations

from abc import ABC, abstractmethod
from functools import singledispatch
from typing import Generic, Sequence, TypeVar

# ---- 1. Polimorfismo de subtipo: um contrato, várias implementações -------------
# Contrato de Notifier.send(to, text):
#   pré:  to não vazio; text não vazio, até 1000 caracteres
#   pós:  devolve um id (str não vazia); levanta ValueError só se a pré-condição falhar


class Notifier(ABC):
    @abstractmethod
    def send(self, to: str, text: str) -> str: ...


class EmailNotifier(Notifier):
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    def send(self, to: str, text: str) -> str:
        _check(to, text)
        self.sent.append((to, text))
        return f"email-{len(self.sent)}"


class SmsNotifier(Notifier):
    """Divide em partes de 160 caracteres: aceita tudo que o contrato aceita."""

    def __init__(self) -> None:
        self.parts = 0

    def send(self, to: str, text: str) -> str:
        _check(to, text)
        self.parts += -(-len(text) // 160)
        return f"sms-{self.parts}"


class PushNotifier(Notifier):
    def send(self, to: str, text: str) -> str:
        _check(to, text)
        return "push-1"


def _check(to: str, text: str) -> None:
    if not to or not text or len(text) > 1000:
        raise ValueError("invalid arguments")


# Subtipos que violam Liskov:
class StrictSms(SmsNotifier):
    """Reforça a pré-condição: recusa texto acima de 160, que o contrato aceita."""

    def send(self, to: str, text: str) -> str:
        if len(text) > 160:
            raise ValueError("sms too long")
        return super().send(to, text)


class SilentNotifier(Notifier):
    """Enfraquece a pós-condição: não devolve id."""

    def send(self, to: str, text: str) -> str:  # type: ignore[override]
        _check(to, text)
        return None  # type: ignore[return-value]


def broadcast(notifiers: Sequence[Notifier], to: str, text: str) -> list[str]:
    """Quem usa o contrato não pergunta o tipo."""
    return [n.send(to, text) for n in notifiers]


def check_contract(make) -> list[str]:
    """Teste de contrato: roda contra qualquer implementação. Devolve as violações."""
    n, bad = make(), []
    for text in ("oi", "x" * 160, "x" * 161, "x" * 1000):
        try:
            r = n.send("ana", text)
        except ValueError:
            bad.append(f"recusou texto válido de {len(text)} caracteres")
            continue
        if not isinstance(r, str) or not r:
            bad.append(f"não devolveu id para texto de {len(text)} caracteres")
    for to, text in (("", "oi"), ("ana", ""), ("ana", "x" * 1001)):
        try:
            n.send(to, text)
            bad.append("aceitou entrada inválida")
        except ValueError:
            pass
    return bad


# ---- 2. Polimorfismo paramétrico: o mesmo código para qualquer tipo ---------------
T = TypeVar("T")


class Box(Generic[T]):
    def __init__(self, value: T) -> None:
        self._value = value

    def get(self) -> T:
        return self._value

    def map(self, f) -> "Box":
        return Box(f(self._value))


def first(xs: Sequence[T]) -> T:
    if not xs:
        raise IndexError("empty")
    return xs[0]


# ---- 3. Polimorfismo ad hoc: comportamentos diferentes por tipo, sem herança ------
class Money:
    __slots__ = ("cents",)

    def __init__(self, cents: int) -> None:
        self.cents = cents

    def __add__(self, other):
        if isinstance(other, Money):
            return Money(self.cents + other.cents)
        return NotImplemented  # deixa o outro lado tentar; se ninguém souber, vira TypeError

    def __radd__(self, other):
        if other == 0:  # permite sum([...])
            return self
        return NotImplemented

    def __eq__(self, other):
        return isinstance(other, Money) and self.cents == other.cents

    def __hash__(self):
        return hash(self.cents)


@singledispatch
def describe(x) -> str:
    return f"objeto {type(x).__name__}"


@describe.register
def _(x: int) -> str:
    return f"inteiro {x}"


@describe.register
def _(x: str) -> str:
    return f"texto de {len(x)} letras"


@describe.register
def _(x: list) -> str:
    return f"lista de {len(x)} itens"


def describe_ifs(x) -> str:
    if isinstance(x, int):
        return f"inteiro {x}"
    if isinstance(x, str):
        return f"texto de {len(x)} letras"
    if isinstance(x, list):
        return f"lista de {len(x)} itens"
    return f"objeto {type(x).__name__}"


# Versões que só devolvem uma constante, para medir o despacho sem o custo de montar texto.
@singledispatch
def kind(x) -> str:
    return "other"


@kind.register
def _(x: int) -> str:
    return "int"


@kind.register
def _(x: str) -> str:
    return "str"


@kind.register
def _(x: list) -> str:
    return "list"


def kind_ifs(x) -> str:
    if isinstance(x, int):
        return "int"
    if isinstance(x, str):
        return "str"
    if isinstance(x, list):
        return "list"
    return "other"
