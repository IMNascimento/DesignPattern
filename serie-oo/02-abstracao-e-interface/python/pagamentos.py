"""Artigo 2 da série de OO: abstração e interface.

Dois domínios pequenos: um gateway de pagamento (contrato, nominal e estrutural)
e um repositório de pedidos (onde a abstração vaza erro e desempenho).
"""
from __future__ import annotations

import sqlite3
from abc import ABC, abstractmethod
from typing import Protocol, runtime_checkable


class PaymentDeclined(Exception):
    pass


class DuplicateOrder(Exception):
    pass


class OrderNotFound(KeyError):
    pass


# ---- contrato nominal: ABC ------------------------------------------------
class GatewayABC(ABC):
    @abstractmethod
    def charge(self, amount_cents: int, token: str) -> str:
        """Cobra e devolve o id do recibo. Levanta PaymentDeclined se recusar."""


class FakeGateway(GatewayABC):
    def __init__(self) -> None:
        self.charges: list[tuple[int, str]] = []

    def charge(self, amount_cents: int, token: str) -> str:
        self.charges.append((amount_cents, token))
        return f"rcpt-{len(self.charges)}"


# ---- contrato estrutural: Protocol (sem herança) --------------------------
class GatewayProto(Protocol):
    def charge(self, amount_cents: int, token: str) -> str: ...


@runtime_checkable
class GatewayRuntime(Protocol):
    def charge(self, amount_cents: int, token: str) -> str: ...


class StructuralGateway:
    """Não herda de nada, só tem o método certo."""

    def charge(self, amount_cents: int, token: str) -> str:
        return "rcpt-structural"


class DecliningGateway:
    def charge(self, amount_cents: int, token: str) -> str:
        raise PaymentDeclined(token)


class NoChargeMethod:
    pass


class Checkout:
    """Depende do contrato, não de uma implementação."""

    def __init__(self, gateway: GatewayProto) -> None:
        self._gateway = gateway

    def pay(self, amount_cents: int, token: str) -> str:
        if amount_cents <= 0:
            raise ValueError("amount must be positive")
        return self._gateway.charge(amount_cents, token)


class Layer:
    """Uma camada que só delega (para medir o custo de empilhar camadas)."""

    def __init__(self, inner: GatewayProto) -> None:
        self._inner = inner

    def charge(self, amount_cents: int, token: str) -> str:
        return self._inner.charge(amount_cents, token)


def stack(inner: GatewayProto, layers: int) -> GatewayProto:
    for _ in range(layers):
        inner = Layer(inner)
    return inner


# ---- repositório: onde a abstração vaza -----------------------------------
class OrderRepo(ABC):
    @abstractmethod
    def add(self, order_id: str, total: int) -> None:
        """Levanta DuplicateOrder se o id já existe."""

    @abstractmethod
    def get(self, order_id: str) -> int:
        """Devolve o total. Levanta OrderNotFound se não existe."""

    @abstractmethod
    def get_many(self, ids: list[str]) -> dict[str, int]:
        """Devolve só os ids que existem."""


class MemoryRepo(OrderRepo):
    def __init__(self) -> None:
        self._d: dict[str, int] = {}

    def add(self, order_id: str, total: int) -> None:
        if order_id in self._d:
            raise DuplicateOrder(order_id)
        self._d[order_id] = total

    def get(self, order_id: str) -> int:
        try:
            return self._d[order_id]
        except KeyError:
            raise OrderNotFound(order_id) from None

    def get_many(self, ids: list[str]) -> dict[str, int]:
        return {i: self._d[i] for i in ids if i in self._d}


class LeakySqliteRepo(OrderRepo):
    """Implementa a interface mas deixa o erro do banco escapar."""

    def __init__(self) -> None:
        self._c = sqlite3.connect(":memory:")
        self._c.execute("create table orders (id text primary key, total integer not null)")

    def add(self, order_id: str, total: int) -> None:
        self._c.execute("insert into orders values (?, ?)", (order_id, total))  # IntegrityError escapa

    def get(self, order_id: str) -> int:
        row = self._c.execute("select total from orders where id = ?", (order_id,)).fetchone()
        if row is None:
            raise OrderNotFound(order_id)
        return row[0]

    def get_many(self, ids: list[str]) -> dict[str, int]:
        out: dict[str, int] = {}
        for i in range(0, len(ids), 500):
            chunk = ids[i:i + 500]
            q = ",".join("?" * len(chunk))
            out.update(self._c.execute(f"select id, total from orders where id in ({q})", chunk).fetchall())
        return out


class SqliteRepo(LeakySqliteRepo):
    """Traduz o erro do banco para o erro do contrato."""

    def add(self, order_id: str, total: int) -> None:
        try:
            super().add(order_id, total)
        except sqlite3.IntegrityError:
            raise DuplicateOrder(order_id) from None


def place_order(repo: OrderRepo, order_id: str, total: int) -> bool:
    """Idempotente: devolve False se o pedido já existia."""
    try:
        repo.add(order_id, total)
        return True
    except DuplicateOrder:
        return False


def totals_one_by_one(repo: OrderRepo, ids: list[str]) -> dict[str, int]:
    out = {}
    for i in ids:
        try:
            out[i] = repo.get(i)
        except OrderNotFound:
            pass
    return out
