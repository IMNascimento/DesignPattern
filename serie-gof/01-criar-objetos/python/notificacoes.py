"""Os três padrões criacionais do artigo, no mesmo domínio: notificações.

Factory Method : uma subclasse decide qual canal criar.
Abstract Factory: uma fábrica entrega uma família de peças que combinam entre si.
Builder        : monta, passo a passo, um objeto com muitas partes opcionais.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field, replace
from typing import Callable, Protocol


# ---------------------------------------------------------------- Factory Method
class Channel(Protocol):
    def send(self, to: str, text: str) -> str: ...


class EmailChannel:
    def send(self, to: str, text: str) -> str:
        return f"email para {to}: {text}"


class SmsChannel:
    def send(self, to: str, text: str) -> str:
        return f"sms para {to}: {text[:160]}"


class Notifier(ABC):
    """O algoritmo é fixo; só a criação do canal varia."""

    def notify(self, to: str, text: str) -> str:
        channel = self.create_channel()  # o factory method
        return channel.send(to, text)

    @abstractmethod
    def create_channel(self) -> Channel: ...


class EmailNotifier(Notifier):
    def create_channel(self) -> Channel:
        return EmailChannel()


class SmsNotifier(Notifier):
    def create_channel(self) -> Channel:
        return SmsChannel()


# Variante comum em Python: em vez de subclasse, injetar a função que cria.
class CallableNotifier:
    def __init__(self, create_channel: Callable[[], Channel]) -> None:
        self._create_channel = create_channel

    def notify(self, to: str, text: str) -> str:
        return self._create_channel().send(to, text)


# -------------------------------------------------------------- Abstract Factory
class Sender(Protocol):
    def deliver(self, to: str, body: str) -> str: ...


class Template(Protocol):
    def render(self, name: str) -> str: ...


class RateLimiter(Protocol):
    def allow(self, calls_in_last_minute: int) -> bool: ...


class EmailSender:
    def deliver(self, to: str, body: str) -> str:
        return f"[smtp] {to}: {body}"


class EmailTemplate:
    def render(self, name: str) -> str:
        return f"Assunto: Olá, {name}\n\nCorpo longo em HTML para {name}."


class EmailLimiter:
    def allow(self, calls_in_last_minute: int) -> bool:
        return calls_in_last_minute < 600


class SmsSender:
    def deliver(self, to: str, body: str) -> str:
        return f"[sms-gateway] {to}: {body}"


class SmsTemplate:
    def render(self, name: str) -> str:
        return f"Olá, {name}!"[:160]


class SmsLimiter:
    def allow(self, calls_in_last_minute: int) -> bool:
        return calls_in_last_minute < 30


class StackFactory(ABC):
    """Uma fábrica por família. Quem usa nunca mistura peças de famílias diferentes."""

    @abstractmethod
    def create_sender(self) -> Sender: ...

    @abstractmethod
    def create_template(self) -> Template: ...

    @abstractmethod
    def create_limiter(self) -> RateLimiter: ...


class EmailStack(StackFactory):
    def create_sender(self) -> Sender:
        return EmailSender()

    def create_template(self) -> Template:
        return EmailTemplate()

    def create_limiter(self) -> RateLimiter:
        return EmailLimiter()


class SmsStack(StackFactory):
    def create_sender(self) -> Sender:
        return SmsSender()

    def create_template(self) -> Template:
        return SmsTemplate()

    def create_limiter(self) -> RateLimiter:
        return SmsLimiter()


def send_welcome(stack: StackFactory, to: str, name: str, calls_last_minute: int) -> str:
    """Este código não sabe qual família recebeu."""
    if not stack.create_limiter().allow(calls_last_minute):
        return "limite excedido"
    body = stack.create_template().render(name)
    return stack.create_sender().deliver(to, body)


# ----------------------------------------------------------------------- Builder
@dataclass(frozen=True)
class Message:
    to: tuple[str, ...]
    subject: str
    body: str
    cc: tuple[str, ...] = ()
    attachments: tuple[str, ...] = ()
    priority: int = 3
    tags: tuple[str, ...] = ()


class MessageBuilder:
    """Versão imutável: cada passo devolve um builder novo (como QuerySet e select())."""

    def __init__(self, _state: dict | None = None) -> None:
        self._s = _state or {"to": (), "cc": (), "attachments": (), "tags": (),
                             "subject": None, "body": None, "priority": 3}

    def _with(self, **changes) -> "MessageBuilder":
        return MessageBuilder({**self._s, **changes})

    def to(self, address: str) -> "MessageBuilder":
        return self._with(to=self._s["to"] + (address,))

    def cc(self, address: str) -> "MessageBuilder":
        return self._with(cc=self._s["cc"] + (address,))

    def subject(self, text: str) -> "MessageBuilder":
        return self._with(subject=text)

    def body(self, text: str) -> "MessageBuilder":
        return self._with(body=text)

    def attach(self, path: str) -> "MessageBuilder":
        return self._with(attachments=self._s["attachments"] + (path,))

    def tag(self, name: str) -> "MessageBuilder":
        return self._with(tags=self._s["tags"] + (name,))

    def priority(self, level: int) -> "MessageBuilder":
        return self._with(priority=level)

    def build(self) -> Message:
        s = self._s
        if not s["to"]:
            raise ValueError("a mensagem precisa de ao menos um destinatário")
        if not s["subject"] or s["body"] is None:
            raise ValueError("assunto e corpo são obrigatórios")
        if not 1 <= s["priority"] <= 5:
            raise ValueError("prioridade deve estar entre 1 e 5")
        if len(s["attachments"]) > 10:
            raise ValueError("no máximo 10 anexos")
        return Message(**s)


class MutableMessageBuilder:
    """Versão mutável: cada passo muda o próprio objeto e devolve self (como o knex)."""

    def __init__(self) -> None:
        self._to: list[str] = []
        self._cc: list[str] = []
        self._attachments: list[str] = []
        self._tags: list[str] = []
        self._subject: str | None = None
        self._body: str | None = None
        self._priority = 3

    def to(self, address: str) -> "MutableMessageBuilder":
        self._to.append(address)
        return self

    def cc(self, address: str) -> "MutableMessageBuilder":
        self._cc.append(address)
        return self

    def subject(self, text: str) -> "MutableMessageBuilder":
        self._subject = text
        return self

    def body(self, text: str) -> "MutableMessageBuilder":
        self._body = text
        return self

    def attach(self, path: str) -> "MutableMessageBuilder":
        self._attachments.append(path)
        return self

    def tag(self, name: str) -> "MutableMessageBuilder":
        self._tags.append(name)
        return self

    def priority(self, level: int) -> "MutableMessageBuilder":
        self._priority = level
        return self

    def build(self) -> Message:
        if not self._to:
            raise ValueError("a mensagem precisa de ao menos um destinatário")
        if not self._subject or self._body is None:
            raise ValueError("assunto e corpo são obrigatórios")
        if not 1 <= self._priority <= 5:
            raise ValueError("prioridade deve estar entre 1 e 5")
        if len(self._attachments) > 10:
            raise ValueError("no máximo 10 anexos")
        return Message(tuple(self._to), self._subject, self._body, tuple(self._cc),
                       tuple(self._attachments), self._priority, tuple(self._tags))


def message_with_defaults(**kw) -> Message:
    """A alternativa sem padrão: dataclass com defaults + replace()."""
    return replace(Message(to=(), subject="", body=""), **kw)
