"""Adapter, Facade e Bridge no mesmo domínio: pagamentos e pedidos.

Adapter : dois SDKs de pagamento com interfaces diferentes viram uma só.
Facade  : uma chamada simples esconde inventário, pagamento, frete e aviso.
Bridge  : tipos de notificação e canais de envio variam de forma independente.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Protocol


# ---------------------------------------------------------------------- Adapter
@dataclass(frozen=True)
class Receipt:
    id: str
    ok: bool


class PaymentGateway(Protocol):
    """A interface que o nosso sistema espera: valor em centavos, moeda, token do cartão."""

    def charge(self, amount_cents: int, currency: str, card_token: str) -> Receipt: ...


# SDKs de terceiros: não podemos mudá-los e eles não combinam entre si.
class LegacyBankSdk:
    """Valor em reais (float), resposta em dicionário, status em texto."""

    def make_payment(self, value_reais: float, card: str) -> dict:
        approved = value_reais <= 1000 and card.startswith("ok")
        return {"status": "APPROVED" if approved else "DENIED", "tx": f"LB-{int(value_reais * 100)}"}


@dataclass
class _Charge:
    id: str
    paid: bool


class ModernPspSdk:
    """Valor em unidade menor (centavos), resposta em objeto, moeda em minúsculas."""

    def create_charge(self, amount_minor: int, cur: str, source: str) -> _Charge:
        assert cur == cur.lower(), "este SDK exige a moeda em minúsculas"
        return _Charge(f"PSP-{amount_minor}", amount_minor <= 100_000 and source.startswith("ok"))


class LegacyBankAdapter:
    def __init__(self, sdk: LegacyBankSdk) -> None:
        self._sdk = sdk

    def charge(self, amount_cents: int, currency: str, card_token: str) -> Receipt:
        res = self._sdk.make_payment(amount_cents / 100, card_token)   # centavos -> reais
        return Receipt(res["tx"], res["status"] == "APPROVED")


class ModernPspAdapter:
    def __init__(self, sdk: ModernPspSdk) -> None:
        self._sdk = sdk

    def charge(self, amount_cents: int, currency: str, card_token: str) -> Receipt:
        ch = self._sdk.create_charge(amount_cents, currency.lower(), card_token)
        return Receipt(ch.id, ch.paid)


# ----------------------------------------------------------------------- Facade
class Inventory:
    def __init__(self, stock: dict[str, int]) -> None:
        self.stock = dict(stock)

    def reserve(self, sku: str, qty: int) -> bool:
        if self.stock.get(sku, 0) < qty:
            return False
        self.stock[sku] -= qty
        return True

    def release(self, sku: str, qty: int) -> None:
        self.stock[sku] = self.stock.get(sku, 0) + qty


class Shipping:
    def quote(self, sku: str, qty: int) -> int:
        return 1500 + 200 * qty  # centavos

    def create(self, sku: str, qty: int) -> str:
        return f"TRK-{sku}-{qty}"


class Ledger:
    def __init__(self) -> None:
        self.entries: list[tuple] = []

    def record(self, *entry) -> None:
        self.entries.append(entry)


class Mailer:
    def __init__(self) -> None:
        self.sent: list[str] = []

    def send(self, to: str, text: str) -> None:
        self.sent.append(f"{to}: {text}")


@dataclass
class Order:
    sku: str
    qty: int
    unit_cents: int
    email: str
    card_token: str


@dataclass
class OrderResult:
    ok: bool
    reason: str = ""
    tracking: str = ""


class CheckoutFacade:
    """Uma chamada, cinco subsistemas. A ordem e a compensação ficam aqui, não no cliente."""

    def __init__(self, inventory: Inventory, gateway: PaymentGateway, shipping: Shipping,
                 ledger: Ledger, mailer: Mailer) -> None:
        self.inventory, self.gateway, self.shipping = inventory, gateway, shipping
        self.ledger, self.mailer = ledger, mailer

    def place_order(self, order: Order) -> OrderResult:
        if not self.inventory.reserve(order.sku, order.qty):
            return OrderResult(False, "sem estoque")
        total = order.unit_cents * order.qty + self.shipping.quote(order.sku, order.qty)
        receipt = self.gateway.charge(total, "BRL", order.card_token)
        if not receipt.ok:
            self.inventory.release(order.sku, order.qty)  # compensação: devolve a reserva
            return OrderResult(False, "pagamento recusado")
        tracking = self.shipping.create(order.sku, order.qty)
        self.ledger.record(receipt.id, total, tracking)
        self.mailer.send(order.email, f"pedido pago, rastreio {tracking}")
        return OrderResult(True, tracking=tracking)


def place_order_manually(inventory, gateway, shipping, ledger, mailer, order: Order) -> OrderResult:
    """O mesmo fluxo sem a fachada: tudo isso vai para o código de quem chama."""
    if not inventory.reserve(order.sku, order.qty):
        return OrderResult(False, "sem estoque")
    total = order.unit_cents * order.qty + shipping.quote(order.sku, order.qty)
    receipt = gateway.charge(total, "BRL", order.card_token)
    if not receipt.ok:
        inventory.release(order.sku, order.qty)
        return OrderResult(False, "pagamento recusado")
    tracking = shipping.create(order.sku, order.qty)
    ledger.record(receipt.id, total, tracking)
    mailer.send(order.email, f"pedido pago, rastreio {tracking}")
    return OrderResult(True, tracking=tracking)


# ----------------------------------------------------------------------- Bridge
class Channel(ABC):
    """O lado da implementação: como a mensagem sai."""

    @abstractmethod
    def deliver(self, to: str, text: str) -> str: ...


class EmailChannel(Channel):
    def deliver(self, to: str, text: str) -> str:
        return f"[email] {to}: {text}"


class SmsChannel(Channel):
    def deliver(self, to: str, text: str) -> str:
        return f"[sms] {to}: {text[:60]}"


class SlackChannel(Channel):
    def deliver(self, to: str, text: str) -> str:
        return f"[slack] #{to}: {text}"


class Notification(ABC):
    """O lado da abstração: o que se quer dizer. Guarda uma ponte (bridge) para o canal."""

    def __init__(self, channel: Channel) -> None:
        self.channel = channel

    @abstractmethod
    def send(self, to: str, subject: str) -> str: ...


class Alert(Notification):
    def send(self, to: str, subject: str) -> str:
        return self.channel.deliver(to, f"ALERTA: {subject}")


class Report(Notification):
    def send(self, to: str, subject: str) -> str:
        return self.channel.deliver(to, f"Relatório diário: {subject}")


# Sem a ponte: uma classe para cada combinação (abstração x canal).
class AlertEmail:
    def send(self, to: str, subject: str) -> str:
        return f"[email] {to}: ALERTA: {subject}"


class AlertSms:
    def send(self, to: str, subject: str) -> str:
        return f"[sms] {to}: {f'ALERTA: {subject}'[:60]}"


class AlertSlack:
    def send(self, to: str, subject: str) -> str:
        return f"[slack] #{to}: ALERTA: {subject}"


class ReportEmail:
    def send(self, to: str, subject: str) -> str:
        return f"[email] {to}: Relatório diário: {subject}"


class ReportSms:
    def send(self, to: str, subject: str) -> str:
        return f"[sms] {to}: {f'Relatório diário: {subject}'[:60]}"


class ReportSlack:
    def send(self, to: str, subject: str) -> str:
        return f"[slack] #{to}: Relatório diário: {subject}"
