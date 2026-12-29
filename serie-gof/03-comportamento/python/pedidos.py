"""Strategy, State e Template Method no mesmo domínio: pedidos de uma loja.

Strategy        : o cálculo do frete é trocável.
State           : o pedido muda de comportamento conforme seu estado.
Template Method : a importação de pedidos tem passos fixos e etapas que variam.
"""
from __future__ import annotations

import csv
import io
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Protocol


# --------------------------------------------------------------------- Strategy
class ShippingStrategy(Protocol):
    def cost(self, weight_kg: float, distance_km: float) -> float: ...


class StandardShipping:
    def cost(self, weight_kg: float, distance_km: float) -> float:
        return 5 + 0.8 * weight_kg + 0.02 * distance_km


class ExpressShipping:
    def cost(self, weight_kg: float, distance_km: float) -> float:
        return 12 + 1.5 * weight_kg + 0.05 * distance_km


class PickupShipping:
    def cost(self, weight_kg: float, distance_km: float) -> float:
        return 0.0


class Checkout:
    def __init__(self, shipping: ShippingStrategy) -> None:
        self.shipping = shipping

    def total(self, items_total: float, weight_kg: float, distance_km: float) -> float:
        return items_total + self.shipping.cost(weight_kg, distance_km)


# A versão em funções: em Python, uma função já é uma estratégia.
def standard(weight_kg: float, distance_km: float) -> float:
    return 5 + 0.8 * weight_kg + 0.02 * distance_km


def express(weight_kg: float, distance_km: float) -> float:
    return 12 + 1.5 * weight_kg + 0.05 * distance_km


def pickup(weight_kg: float, distance_km: float) -> float:
    return 0.0


SHIPPING_FUNCS: dict[str, Callable[[float, float], float]] = {
    "standard": standard, "express": express, "pickup": pickup,
    **{f"carrier{i}": (lambda w, d, i=i: 4 + i + 0.7 * w + 0.01 * d) for i in range(5)},
}


def shipping_if_chain(kind: str, weight_kg: float, distance_km: float) -> float:
    """Sem o padrão: um if/elif que cresce a cada transportadora."""
    if kind == "pickup":
        return 0.0
    elif kind == "standard":
        return 5 + 0.8 * weight_kg + 0.02 * distance_km
    elif kind == "express":
        return 12 + 1.5 * weight_kg + 0.05 * distance_km
    elif kind == "carrier0":
        return 4 + 0 + 0.7 * weight_kg + 0.01 * distance_km
    elif kind == "carrier1":
        return 4 + 1 + 0.7 * weight_kg + 0.01 * distance_km
    elif kind == "carrier2":
        return 4 + 2 + 0.7 * weight_kg + 0.01 * distance_km
    elif kind == "carrier3":
        return 4 + 3 + 0.7 * weight_kg + 0.01 * distance_km
    elif kind == "carrier4":
        return 4 + 4 + 0.7 * weight_kg + 0.01 * distance_km
    raise ValueError(kind)


# ------------------------------------------------------------------------ State
class IllegalTransition(Exception):
    pass


class OrderState(ABC):
    """Cada estado decide o que cada evento faz. O padrão: o que não é permitido, falha aqui."""

    name = "?"

    def pay(self, order: "Order") -> None:
        raise IllegalTransition(f"não dá para pagar um pedido {self.name}")

    def ship(self, order: "Order") -> None:
        raise IllegalTransition(f"não dá para enviar um pedido {self.name}")

    def deliver(self, order: "Order") -> None:
        raise IllegalTransition(f"não dá para entregar um pedido {self.name}")

    def cancel(self, order: "Order") -> None:
        raise IllegalTransition(f"não dá para cancelar um pedido {self.name}")


class Pending(OrderState):
    name = "pendente"

    def pay(self, order: "Order") -> None:
        order._state = Paid()

    def cancel(self, order: "Order") -> None:
        order._state = Canceled()


class Paid(OrderState):
    name = "pago"

    def ship(self, order: "Order") -> None:
        order._state = Shipped()

    def cancel(self, order: "Order") -> None:
        order._state = Canceled()


class Shipped(OrderState):
    name = "enviado"

    def deliver(self, order: "Order") -> None:
        order._state = Delivered()


class Delivered(OrderState):
    name = "entregue"


class Canceled(OrderState):
    name = "cancelado"


class Order:
    def __init__(self) -> None:
        self._state: OrderState = Pending()

    @property
    def status(self) -> str:
        return self._state.name

    def pay(self) -> None:
        self._state.pay(self)

    def ship(self) -> None:
        self._state.ship(self)

    def deliver(self) -> None:
        self._state.deliver(self)

    def cancel(self) -> None:
        self._state.cancel(self)


# Alternativa 1: tabela de transições (a máquina de estados "de dados").
class Status(str, Enum):
    PENDING = "pendente"
    PAID = "pago"
    SHIPPED = "enviado"
    DELIVERED = "entregue"
    CANCELED = "cancelado"


TRANSITIONS: dict[tuple[Status, str], Status] = {
    (Status.PENDING, "pay"): Status.PAID,
    (Status.PENDING, "cancel"): Status.CANCELED,
    (Status.PAID, "ship"): Status.SHIPPED,
    (Status.PAID, "cancel"): Status.CANCELED,
    (Status.SHIPPED, "deliver"): Status.DELIVERED,
}


class TableOrder:
    def __init__(self) -> None:
        self.state = Status.PENDING

    @property
    def status(self) -> str:
        return self.state.value

    def apply(self, event: str) -> None:
        nxt = TRANSITIONS.get((self.state, event))
        if nxt is None:
            raise IllegalTransition(f"não dá para {event} um pedido {self.state.value}")
        self.state = nxt


# Alternativa 2: if/elif sobre texto, sem padrão nenhum (como o asyncio.Future faz).
class FlagOrder:
    def __init__(self) -> None:
        self.state = "pendente"

    @property
    def status(self) -> str:
        return self.state

    def apply(self, event: str) -> None:
        s = self.state
        if event == "pay" and s == "pendente":
            self.state = "pago"
        elif event == "ship" and s == "pago":
            self.state = "enviado"
        elif event == "deliver" and s == "enviado":
            self.state = "entregue"
        elif event == "cancel" and s in ("pendente", "pago"):
            self.state = "cancelado"
        else:
            raise IllegalTransition(f"não dá para {event} um pedido {s}")


# ------------------------------------------------------------- Template Method
@dataclass
class ImportResult:
    read: int
    valid: int
    saved: int


class OrderImporter(ABC):
    """O esqueleto é fixo: ler, validar, transformar, gravar. As etapas variam."""

    def run(self, raw: str) -> ImportResult:  # o template method
        rows = self.parse(raw)
        valid = [r for r in rows if self.validate(r)]
        items = [self.transform(r) for r in valid]
        self.save(items)
        return ImportResult(len(rows), len(valid), len(items))

    @abstractmethod
    def parse(self, raw: str) -> list[dict]: ...

    def validate(self, row: dict) -> bool:  # gancho (hook) com comportamento padrão
        return bool(row.get("id")) and float(row.get("total", 0)) >= 0

    def transform(self, row: dict) -> dict:  # gancho
        return {"id": str(row["id"]), "total": float(row["total"])}

    @abstractmethod
    def save(self, items: list[dict]) -> None: ...


class MemoryStore:
    def __init__(self) -> None:
        self.items: list[dict] = []


class CsvImporter(OrderImporter):
    def __init__(self, store: MemoryStore) -> None:
        self.store = store

    def parse(self, raw: str) -> list[dict]:
        return list(csv.DictReader(io.StringIO(raw)))

    def save(self, items: list[dict]) -> None:
        self.store.items.extend(items)


class JsonImporter(OrderImporter):
    def __init__(self, store: MemoryStore) -> None:
        self.store = store

    def parse(self, raw: str) -> list[dict]:
        return json.loads(raw)

    def validate(self, row: dict) -> bool:  # sobrescreve o gancho
        return super().validate(row) and row.get("currency", "BRL") == "BRL"

    def save(self, items: list[dict]) -> None:
        self.store.items.extend(items)


class SneakyImporter(CsvImporter):
    """Nada impede uma subclasse de sobrescrever o próprio template e pular a validação."""

    def run(self, raw: str) -> ImportResult:
        rows = self.parse(raw)
        self.save([self.transform(r) for r in rows])
        return ImportResult(len(rows), len(rows), len(rows))


# A versão em funções: o esqueleto recebe as etapas como argumentos.
def run_import(parse, validate, transform, save, raw: str) -> ImportResult:
    rows = parse(raw)
    valid = [r for r in rows if validate(r)]
    items = [transform(r) for r in valid]
    save(items)
    return ImportResult(len(rows), len(valid), len(items))


def default_validate(row: dict) -> bool:
    return bool(row.get("id")) and float(row.get("total", 0)) >= 0


def default_transform(row: dict) -> dict:
    return {"id": str(row["id"]), "total": float(row["total"])}


def make_csv(n: int) -> str:
    lines = ["id,total"] + [f"{i},{i % 50 + 0.5}" for i in range(n)] + [",9.0", "x,-3"]
    return "\n".join(lines)
