"""Artigo 3 da série de OO: associação, agregação e composição.

- Associação: Order referencia Customer (o cliente vive sem o pedido).
- Agregação: Segment agrupa Customers (apagar o segmento não apaga os clientes).
- Composição: Order possui LineItems (o item não existe sem o pedido).
"""
from __future__ import annotations

import weakref
from dataclasses import dataclass


@dataclass(eq=False)
class Customer:
    name: str


class Segment:
    """Agregação: agrupa clientes que existem por conta própria."""

    def __init__(self, name: str, customers: list[Customer]) -> None:
        self.name = name
        self._customers = list(customers)  # cópia defensiva: não compartilha a lista do chamador

    def add(self, c: Customer) -> None:
        if c not in self._customers:
            self._customers.append(c)

    @property
    def customers(self) -> tuple[Customer, ...]:
        return tuple(self._customers)


class AliasedSegment:
    """Versão com o erro comum: guarda a lista do chamador."""

    def __init__(self, name: str, customers: list[Customer]) -> None:
        self.name = name
        self._customers = customers

    @property
    def customers(self) -> tuple[Customer, ...]:
        return tuple(self._customers)


class LineItem:
    """Só o Order cria um LineItem (composição); não há referência de volta."""

    def __init__(self, sku: str, qty: int, unit_cents: int) -> None:
        if qty <= 0 or unit_cents < 0:
            raise ValueError("qty must be > 0 and price >= 0")
        self.sku, self.qty, self.unit_cents = sku, qty, unit_cents

    @property
    def total(self) -> int:
        return self.qty * self.unit_cents


class Order:
    """Associação com Customer (referência) e composição com LineItem (posse)."""

    def __init__(self, customer: Customer) -> None:
        self.customer = customer
        self._items: list[LineItem] = []

    def add_item(self, sku: str, qty: int, unit_cents: int) -> LineItem:
        item = LineItem(sku, qty, unit_cents)
        self._items.append(item)
        return item

    @property
    def items(self) -> tuple[LineItem, ...]:
        return tuple(self._items)

    @property
    def total(self) -> int:
        return sum(i.total for i in self._items)


# ---- referência de volta (filho -> pai): forte cria ciclo, fraca não ----------
class StrongItem:
    def __init__(self, order: "StrongOrder", sku: str) -> None:
        self.order = order
        self.sku = sku


class StrongOrder:
    def __init__(self) -> None:
        self.items: list[StrongItem] = []

    def add(self, sku: str) -> StrongItem:
        it = StrongItem(self, sku)
        self.items.append(it)
        return it


class WeakItem:
    def __init__(self, order: "WeakOrder", sku: str) -> None:
        self._order = weakref.ref(order)
        self.sku = sku

    @property
    def order(self) -> "WeakOrder | None":
        return self._order()


class WeakOrder:
    def __init__(self) -> None:
        self.items: list[WeakItem] = []

    def add(self, sku: str) -> WeakItem:
        it = WeakItem(self, sku)
        self.items.append(it)
        return it
