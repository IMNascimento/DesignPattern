"""Chain of Responsibility, Command e Memento: o pedido vira objeto.

Chain of Responsibility: uma requisição passa por uma cadeia de tratadores; cada um trata ou repassa.
Command               : uma operação do editor vira um objeto que sabe se executar e se desfazer.
Memento               : o estado do documento é guardado numa cápsula e restaurado depois.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Callable, Optional


# ------------------------------------------------------- Chain of Responsibility
@dataclass
class Request:
    ip: str
    user: Optional[str]
    body: str


@dataclass(frozen=True)
class Response:
    status: int
    message: str = ""


class Handler(ABC):
    """Versão clássica: cada tratador guarda o próximo e decide se repassa."""

    def __init__(self) -> None:
        self._next: Optional[Handler] = None

    def then(self, nxt: "Handler") -> "Handler":
        self._next = nxt
        return nxt

    def handle(self, req: Request) -> Response:
        rejection = self.check(req)
        if rejection is not None:
            return rejection
        return self._next.handle(req) if self._next else Response(200, "ok")

    @abstractmethod
    def check(self, req: Request) -> Optional[Response]: ...


class AuthHandler(Handler):
    def check(self, req: Request) -> Optional[Response]:
        return None if req.user else Response(401, "não autenticado")


class RateLimitHandler(Handler):
    def __init__(self, limit: int) -> None:
        super().__init__()
        self.limit, self.seen = limit, {}

    def check(self, req: Request) -> Optional[Response]:
        self.seen[req.ip] = self.seen.get(req.ip, 0) + 1
        return Response(429, "muitas requisições") if self.seen[req.ip] > self.limit else None


class ValidationHandler(Handler):
    def check(self, req: Request) -> Optional[Response]:
        return None if req.body.strip() else Response(422, "corpo vazio")


def classic_chain(limit: int = 3) -> Handler:
    auth = AuthHandler()
    auth.then(RateLimitHandler(limit)).then(ValidationHandler())
    return auth


# Versão "middleware" (como o Django): cada camada embrulha a próxima e decide se chama.
View = Callable[[Request], Response]


def auth_mw(nxt: View) -> View:
    def mw(req: Request) -> Response:
        return nxt(req) if req.user else Response(401, "não autenticado")
    return mw


def rate_mw(limit: int) -> Callable[[View], View]:
    seen: dict[str, int] = {}

    def factory(nxt: View) -> View:
        def mw(req: Request) -> Response:
            seen[req.ip] = seen.get(req.ip, 0) + 1
            return Response(429, "muitas requisições") if seen[req.ip] > limit else nxt(req)
        return mw
    return factory


def validation_mw(nxt: View) -> View:
    def mw(req: Request) -> Response:
        return nxt(req) if req.body.strip() else Response(422, "corpo vazio")
    return mw


def build_middleware(middlewares: list, final: View) -> View:
    handler = final
    for mw in reversed(middlewares):   # o primeiro da lista fica por fora, como no Django
        handler = mw(handler)
    return handler


def final_view(req: Request) -> Response:
    return Response(200, "ok")


# Versão plana: uma lista de funções que devolvem uma resposta ou None.
def run_flat(checks: list[Callable[[Request], Optional[Response]]], req: Request) -> Response:
    for check in checks:
        rejection = check(req)
        if rejection is not None:
            return rejection
    return Response(200, "ok")


# ---------------------------------------------------------------------- Command
class Document:
    def __init__(self, lines: list[str] | None = None) -> None:
        self.lines: list[str] = list(lines or [])

    def text(self) -> str:
        return "\n".join(self.lines)

    # Memento: o documento é o "originador"; a cápsula é uma tupla imutável que compartilha as strings.
    def save(self) -> tuple[str, ...]:
        return tuple(self.lines)

    def restore(self, snapshot: tuple[str, ...]) -> None:
        self.lines = list(snapshot)


class Command(ABC):
    @abstractmethod
    def do(self, doc: Document) -> None: ...

    @abstractmethod
    def undo(self, doc: Document) -> None: ...


class InsertLine(Command):
    def __init__(self, index: int, text: str) -> None:
        self.index, self.text = index, text

    def do(self, doc: Document) -> None:
        doc.lines.insert(self.index, self.text)

    def undo(self, doc: Document) -> None:
        del doc.lines[self.index]


class DeleteLine(Command):
    def __init__(self, index: int) -> None:
        self.index, self._old = index, None

    def do(self, doc: Document) -> None:
        self._old = doc.lines.pop(self.index)

    def undo(self, doc: Document) -> None:
        doc.lines.insert(self.index, self._old)


class ReplaceLine(Command):
    def __init__(self, index: int, text: str) -> None:
        self.index, self.text, self._old = index, text, None

    def do(self, doc: Document) -> None:
        self._old = doc.lines[self.index]
        doc.lines[self.index] = self.text

    def undo(self, doc: Document) -> None:
        doc.lines[self.index] = self._old


class Macro(Command):
    """Um comando composto: desfaz na ordem inversa."""

    def __init__(self, commands: list[Command]) -> None:
        self.commands = commands

    def do(self, doc: Document) -> None:
        for c in self.commands:
            c.do(doc)

    def undo(self, doc: Document) -> None:
        for c in reversed(self.commands):
            c.undo(doc)


class CommandHistory:
    def __init__(self, doc: Document) -> None:
        self.doc, self._done, self._undone = doc, [], []

    def execute(self, cmd: Command) -> None:
        cmd.do(self.doc)
        self._done.append(cmd)
        self._undone.clear()

    def undo(self) -> bool:
        if not self._done:
            return False
        cmd = self._done.pop()
        cmd.undo(self.doc)
        self._undone.append(cmd)
        return True

    def redo(self) -> bool:
        if not self._undone:
            return False
        cmd = self._undone.pop()
        cmd.do(self.doc)
        self._done.append(cmd)
        return True


# ---------------------------------------------------------------------- Memento
class SnapshotHistory:
    """Desfazer por cápsulas: guarda o estado inteiro antes de cada edição."""

    def __init__(self, doc: Document) -> None:
        self.doc, self._done, self._undone = doc, [], []

    def execute(self, edit: Callable[[Document], None]) -> None:
        self._done.append(self.doc.save())
        edit(self.doc)
        self._undone.clear()

    def undo(self) -> bool:
        if not self._done:
            return False
        self._undone.append(self.doc.save())
        self.doc.restore(self._done.pop())
        return True

    def redo(self) -> bool:
        if not self._undone:
            return False
        self._done.append(self.doc.save())
        self.doc.restore(self._undone.pop())
        return True
