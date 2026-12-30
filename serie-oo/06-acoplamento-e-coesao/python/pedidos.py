"""Artigo 6 da série de OO: acoplamento e coesão.

Três versões do mesmo domínio:
- A (acoplada): consumidores navegam order.customer.address.city e uma classe faz tudo.
- B (desacoplada): Tell, Don't Ask + Lei de Demeter + dependências injetadas.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


# ---- Dados ----------------------------------------------------------------------
@dataclass
class Address:
    street: str
    city: str
    state: str


@dataclass
class AddressV2:
    """Depois de uma mudança no modelo: `city` virou `locality`."""
    street: str
    locality: str
    state: str


@dataclass
class Customer:
    name: str
    address: Address | AddressV2

    def city(self) -> str:
        """Único lugar que sabe qual versão do endereço está em uso."""
        a = self.address
        return a.city if isinstance(a, Address) else a.locality

    def state(self) -> str:
        return self.address.state


# ---- A: consumidores acoplados à estrutura ---------------------------------------
class OrderA:
    def __init__(self, customer: Customer, total_cents: int) -> None:
        self.customer = customer
        self.total_cents = total_cents


def shipping_label_a(order: OrderA) -> str:
    return f"{order.customer.name}, {order.customer.address.city}/{order.customer.address.state}"


def tax_a(order: OrderA) -> int:
    rate = 18 if order.customer.address.state == "SP" else 12
    return order.total_cents * rate // 100


def report_row_a(order: OrderA) -> str:
    return f"{order.customer.address.city};{order.total_cents}"


# ---- B: o pedido responde; ninguém conhece a estrutura do endereço ---------------
class OrderB:
    def __init__(self, customer: Customer, total_cents: int) -> None:
        self._customer = customer
        self._total = total_cents

    def shipping_city(self) -> str:
        return self._customer.city()

    def shipping_label(self) -> str:
        return f"{self._customer.name}, {self._customer.city()}/{self._customer.state()}"

    def tax_cents(self) -> int:
        rate = 18 if self._customer.state() == "SP" else 12
        return self._total * rate // 100

    def report_row(self) -> str:
        return f"{self._customer.city()};{self._total}"


# ---- Coesão e dependências -------------------------------------------------------
class GodOrderManager:
    """Faz preço, imposto, persistência, e-mail e relatório: cinco razões para mudar."""

    def __init__(self) -> None:
        self.db: dict[int, int] = {}
        self.outbox: list[str] = []
        self.tax_rate = 18
        self.template = "Pedido {id}: {total}"

    def price(self, qty: int, unit: int) -> int:
        return qty * unit

    def tax(self, total: int) -> int:
        return total * self.tax_rate // 100

    def save(self, order_id: int, total: int) -> None:
        self.db[order_id] = total

    def load(self, order_id: int) -> int:
        return self.db[order_id]

    def notify(self, order_id: int) -> None:
        self.outbox.append(self.template.format(id=order_id, total=self.db[order_id]))

    def set_template(self, t: str) -> None:
        self.template = t

    def report(self) -> str:
        return ";".join(f"{k}:{v}" for k, v in self.db.items())


class Mailer(Protocol):
    def send(self, to: str, text: str) -> None: ...


class OrderRepo(Protocol):
    def save(self, order_id: int, total: int) -> None: ...
    def load(self, order_id: int) -> int: ...


class Pricing:
    def __init__(self, tax_rate: int) -> None:
        self._rate = tax_rate

    def total(self, qty: int, unit: int) -> int:
        net = qty * unit
        return net + net * self._rate // 100


class OrderService:
    """Uma responsabilidade: coordenar um pedido. As dependências chegam de fora."""

    def __init__(self, pricing: Pricing, repo: OrderRepo, mailer: Mailer) -> None:
        self._pricing, self._repo, self._mailer = pricing, repo, mailer

    def place(self, order_id: int, customer_email: str, qty: int, unit: int) -> int:
        total = self._pricing.total(qty, unit)
        self._repo.save(order_id, total)
        self._mailer.send(customer_email, f"Pedido {order_id}: {total}")
        return total


class MemoryRepo:
    def __init__(self) -> None:
        self.rows: dict[int, int] = {}

    def save(self, order_id: int, total: int) -> None:
        self.rows[order_id] = total

    def load(self, order_id: int) -> int:
        return self.rows[order_id]


class FakeMailer:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    def send(self, to: str, text: str) -> None:
        self.sent.append((to, text))
