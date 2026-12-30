"""A mesma tela (pedidos de um cliente, com total) em quatro desenhos, no estilo MVT do Django.

A  view gorda ingênua: a consulta e a soma ficam na view e geram N+1 (uma consulta por pedido)
A2 view gorda otimizada: mesma estrutura, com prefetch_related
B  camadas: view -> serviço -> repositório -> DTO (o desenho "limpo" de livro)
C  modelo gordo: o QuerySet sabe calcular o total; a view fica fina
"""
from __future__ import annotations

from dataclasses import dataclass

from django.http import HttpResponse
from django.template import Context, Engine

from loja.models import Customer, Order

TEMPLATE = Engine().from_string(
    "<h1>{{ name }}</h1><ul>{% for o in rows %}<li>#{{ o.number }}: {{ o.total }}</li>{% endfor %}</ul>"
)


def _render(name: str, rows) -> HttpResponse:
    return HttpResponse(TEMPLATE.render(Context({"name": name, "rows": rows})))


# ---- A: view gorda ingênua -----------------------------------------------------------
@dataclass
class Row:
    number: int
    total: int


def orders_a(request, customer_id: int):
    customer = Customer.objects.get(pk=customer_id)
    rows = []
    for o in Order.objects.filter(customer=customer).order_by("number"):      # 1 consulta
        total = sum(i.qty * i.unit_cents for i in o.items.all())              # +1 por pedido
        rows.append(Row(o.number, total))
    return _render(customer.name, rows)


# ---- A2: view gorda otimizada ----------------------------------------------------------
def orders_a2(request, customer_id: int):
    customer = Customer.objects.get(pk=customer_id)
    rows = []
    for o in Order.objects.filter(customer=customer).order_by("number").prefetch_related("items"):
        rows.append(Row(o.number, sum(i.qty * i.unit_cents for i in o.items.all())))
    return _render(customer.name, rows)


# ---- B: camadas -------------------------------------------------------------------------
@dataclass(frozen=True)
class OrderDTO:
    number: int
    total: int


class OrderRepository:
    def fetch_with_items(self, customer_id: int):
        return list(Order.objects.filter(customer_id=customer_id).order_by("number").prefetch_related("items"))

    def customer_name(self, customer_id: int) -> str:
        return Customer.objects.get(pk=customer_id).name


class OrderService:
    def __init__(self, repo: OrderRepository) -> None:
        self._repo = repo

    def list_for_customer(self, customer_id: int) -> tuple[str, list[OrderDTO]]:
        name = self._repo.customer_name(customer_id)
        rows = [OrderDTO(o.number, sum(i.qty * i.unit_cents for i in o.items.all()))
                for o in self._repo.fetch_with_items(customer_id)]
        return name, rows


_service = OrderService(OrderRepository())


def orders_b(request, customer_id: int):
    name, rows = _service.list_for_customer(customer_id)
    return _render(name, rows)


# ---- C: modelo gordo --------------------------------------------------------------------
def orders_c(request, customer_id: int):
    customer = Customer.objects.get(pk=customer_id)
    rows = Order.objects.filter(customer=customer).with_totals().order_by("number")   # 1 consulta, total no banco
    return _render(customer.name, rows)
