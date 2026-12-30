"""Artigo 5 da série de arquitetura: DDD (agregado, repositório, concorrência otimista, contextos).

Contexto Vendas: o agregado Order (com seus itens) protege invariantes e vive numa transação.
Contexto Cobrança: tem a sua própria ideia de "cliente", e uma camada anticorrupção traduz.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field


class DomainError(Exception):
    pass


class ConcurrentModification(Exception):
    pass


@dataclass(frozen=True)
class OrderPlaced:
    order_id: int
    total_cents: int


# ---- Agregado ------------------------------------------------------------------------------------------------------
@dataclass
class Item:
    sku: str
    qty: int
    unit_cents: int


class Order:
    """Raiz do agregado: só ela altera os itens, e as invariantes valem a cada operação."""

    MAX_TOTAL = 1_000_000

    def __init__(self, order_id: int, status: str = "open", version: int = 0, items: list[Item] | None = None) -> None:
        self.id = order_id
        self.status = status
        self.version = version
        self._items: list[Item] = items or []
        self.events: list[object] = []

    @property
    def items(self) -> tuple[Item, ...]:
        return tuple(self._items)

    @property
    def total(self) -> int:
        return sum(i.qty * i.unit_cents for i in self._items)

    def add_item(self, sku: str, qty: int, unit_cents: int) -> None:
        if self.status != "open":
            raise DomainError("order is not open")
        if qty <= 0 or unit_cents < 0:
            raise DomainError("invalid quantity or price")
        for it in self._items:
            if it.sku == sku:                       # invariante: um item por sku
                if (self.total + qty * unit_cents) > self.MAX_TOTAL:
                    raise DomainError("order total limit exceeded")
                it.qty += qty
                return
        if self.total + qty * unit_cents > self.MAX_TOTAL:   # invariante: teto do total
            raise DomainError("order total limit exceeded")
        self._items.append(Item(sku, qty, unit_cents))

    def place(self) -> None:
        if not self._items:
            raise DomainError("empty order")
        self.status = "placed"
        self.events.append(OrderPlaced(self.id, self.total))


# ---- Repositório com bloqueio otimista ----------------------------------------------------------------------------------
def new_db() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", isolation_level=None)
    db.executescript("""
        create table orders (id integer primary key, status text not null, version integer not null);
        create table order_items (order_id integer, sku text, qty integer, unit_cents integer);
        create index ix_items_order on order_items(order_id);
    """)
    return db


class OrderRepository:
    def __init__(self, db: sqlite3.Connection, optimistic: bool = True) -> None:
        self._db, self._opt = db, optimistic

    def create(self, order_id: int) -> Order:
        self._db.execute("insert into orders values (?, 'open', 0)", (order_id,))
        return Order(order_id)

    def load(self, order_id: int) -> Order:
        row = self._db.execute("select status, version from orders where id = ?", (order_id,)).fetchone()
        if row is None:
            raise KeyError(order_id)
        items = [Item(*r) for r in self._db.execute("select sku, qty, unit_cents from order_items where order_id = ?", (order_id,))]
        return Order(order_id, row[0], row[1], items)

    def save(self, order: Order) -> None:
        self._db.execute("begin")
        try:
            if self._opt:
                cur = self._db.execute("update orders set status = ?, version = version + 1 where id = ? and version = ?",
                                       (order.status, order.id, order.version))
                if cur.rowcount == 0:
                    raise ConcurrentModification(f"order {order.id} changed since it was loaded")
            else:
                self._db.execute("update orders set status = ?, version = version + 1 where id = ?", (order.status, order.id))
            self._db.execute("delete from order_items where order_id = ?", (order.id,))
            self._db.executemany("insert into order_items values (?, ?, ?, ?)",
                                 [(order.id, i.sku, i.qty, i.unit_cents) for i in order.items])
            self._db.execute("commit")
            order.version += 1
        except Exception:
            self._db.execute("rollback")
            raise


# ---- Alternativa: item como registro separado, com a regra fora do agregado ------------------------------------------------
def add_item_separate(db: sqlite3.Connection, order_id: int, sku: str, qty: int, unit_cents: int, max_total: int = Order.MAX_TOTAL) -> None:
    """Sem agregado: uma consulta para a invariante e um INSERT. A regra agora vive no serviço, fora do modelo."""
    status = db.execute("select status from orders where id = ?", (order_id,)).fetchone()[0]
    if status != "open":
        raise DomainError("order is not open")
    total = db.execute("select coalesce(sum(qty * unit_cents), 0) from order_items where order_id = ?", (order_id,)).fetchone()[0]
    if total + qty * unit_cents > max_total:
        raise DomainError("order total limit exceeded")
    row = db.execute("select qty from order_items where order_id = ? and sku = ?", (order_id, sku)).fetchone()
    if row:
        db.execute("update order_items set qty = qty + ? where order_id = ? and sku = ?", (qty, order_id, sku))
    else:
        db.execute("insert into order_items values (?, ?, ?, ?)", (order_id, sku, qty, unit_cents))


# ---- Contextos delimitados: a mesma palavra, dois modelos ----------------------------------------------------------------------
@dataclass
class SalesCustomer:
    """Em Vendas, o cliente tem nome de exibição e um segmento comercial."""
    id: int
    display_name: str
    segment: str


@dataclass
class BillingAccount:
    """Em Cobrança, o 'cliente' é um pagador, com documento fiscal e dia de vencimento."""
    payer_id: int
    tax_id: str
    due_day: int


def to_billing_account(c: SalesCustomer, tax_id: str) -> BillingAccount:
    """Camada anticorrupção: Cobrança nunca vê o modelo de Vendas."""
    return BillingAccount(payer_id=c.id, tax_id=tax_id, due_day=5 if c.segment == "enterprise" else 10)
