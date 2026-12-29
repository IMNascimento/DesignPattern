"""Observer e Mediator: reagir a eventos sem acoplar os participantes.

Observer: um objeto avisa quem se inscreveu quando muda (o assunto não conhece os observadores).
Mediator: os participantes falam só com um coordenador, nunca uns com os outros.
"""
from __future__ import annotations

import weakref
from typing import Callable


# --------------------------------------------------------------------- Observer
class Subject:
    """Versão ingênua: lista de referências fortes, laço direto, sem proteção."""

    def __init__(self) -> None:
        self._observers: list[Callable] = []

    def attach(self, fn: Callable) -> None:
        self._observers.append(fn)

    def detach(self, fn: Callable) -> None:
        self._observers.remove(fn)

    def notify(self, event: str) -> None:
        for fn in self._observers:
            fn(event)


class SafeSubject(Subject):
    """Itera sobre uma cópia, então um observador pode se remover durante o aviso."""

    def notify(self, event: str) -> None:
        for fn in list(self._observers):
            fn(event)


class RobustSubject(SafeSubject):
    """Uma falha num observador não impede os outros; os erros voltam para quem avisou."""

    def notify(self, event: str) -> list[tuple[Callable, Exception]]:
        errors = []
        for fn in list(self._observers):
            try:
                fn(event)
            except Exception as err:  # noqa: BLE001
                errors.append((fn, err))
        return errors


class WeakSubject:
    """Guarda referências fracas: um observador esquecido não fica vivo só por estar inscrito."""

    def __init__(self) -> None:
        self._refs: list = []

    def attach(self, obj, method_name: str = "on_event") -> None:
        self._refs.append(weakref.WeakMethod(getattr(obj, method_name)))

    def notify(self, event: str) -> int:
        alive, delivered = [], 0
        for ref in self._refs:
            fn = ref()
            if fn is not None:
                alive.append(ref)
                fn(event)
                delivered += 1
        self._refs = alive
        return delivered


class Listener:
    def __init__(self, payload_size: int = 0) -> None:
        self.seen: list[str] = []
        self.payload = bytearray(payload_size)

    def on_event(self, event: str) -> None:
        self.seen.append(event)


# --------------------------------------------------------------------- Mediator
class ChatRoom:
    """O mediador: sabe quem está na sala e aplica as regras. Os usuários só conhecem a sala."""

    def __init__(self) -> None:
        self._users: dict[str, "User"] = {}
        self.muted: set[str] = set()

    def join(self, user: "User") -> None:
        self._users[user.name] = user
        user.room = self

    def send(self, sender: "User", text: str, to: str | None = None) -> int:
        if sender.name in self.muted:
            return 0
        targets = [self._users[to]] if to else [u for u in self._users.values() if u is not sender]
        for u in targets:
            u.receive(sender.name, text)
        return len(targets)


class User:
    def __init__(self, name: str) -> None:
        self.name, self.room, self.inbox = name, None, []

    def say(self, text: str, to: str | None = None) -> int:
        return self.room.send(self, text, to)

    def receive(self, sender: str, text: str) -> None:
        self.inbox.append((sender, text))


class DirectUser:
    """Sem mediador: cada usuário guarda referência a todos os outros."""

    def __init__(self, name: str) -> None:
        self.name, self.peers, self.inbox = name, [], []

    def say(self, text: str) -> int:
        for p in self.peers:
            p.inbox.append((self.name, text))
        return len(self.peers)


def connect_all(users: list[DirectUser]) -> None:
    for u in users:
        u.peers = [p for p in users if p is not u]


def count_references_direct(n: int) -> int:
    return n * (n - 1)


def count_references_mediated(n: int) -> int:
    return n
