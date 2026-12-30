"""Artigo 4 da série de OO: herança contra composição."""
from __future__ import annotations

from collections import UserDict


# ---- 1. Classe base frágil ---------------------------------------------------
class BagV1:
    """Versão 1 da biblioteca: add_all insere direto, sem chamar add."""

    def __init__(self) -> None:
        self._items: list[object] = []

    def add(self, x: object) -> None:
        self._items.append(x)

    def add_all(self, xs: list[object]) -> None:
        self._items.extend(xs)

    def __len__(self) -> int:
        return len(self._items)


class BagV2(BagV1):
    """Versão 2: add_all passa a chamar add por item (por exemplo, para validar).
    Nada na interface pública mudou."""

    def add_all(self, xs: list[object]) -> None:
        for x in xs:
            self.add(x)


def counting_by_inheritance(base: type[BagV1]) -> type[BagV1]:
    """Subclasse que conta quantos itens entraram, escrita contra a versão 1."""

    class CountingBag(base):  # type: ignore[valid-type, misc]
        def __init__(self) -> None:
            super().__init__()
            self.added = 0

        def add(self, x: object) -> None:
            self.added += 1
            super().add(x)

        def add_all(self, xs: list[object]) -> None:
            self.added += len(xs)
            super().add_all(xs)

    return CountingBag


class CountingBagByComposition:
    """Mesmo comportamento por composição: embrulha qualquer Bag."""

    def __init__(self, inner: BagV1) -> None:
        self._inner = inner
        self.added = 0

    def add(self, x: object) -> None:
        self.added += 1
        self._inner.add(x)

    def add_all(self, xs: list[object]) -> None:
        self.added += len(xs)
        self._inner.add_all(xs)

    def __len__(self) -> int:
        return len(self._inner)


# ---- 2. Herdar de um tipo embutido -------------------------------------------
class LoggedDict(dict):
    """Quer registrar toda escrita, sobrescrevendo __setitem__."""

    def __init__(self, *a, **k) -> None:
        self.writes = 0
        super().__init__(*a, **k)

    def __setitem__(self, k, v) -> None:
        self.writes += 1
        super().__setitem__(k, v)


class LoggedUserDict(UserDict):
    def __init__(self, *a, **k) -> None:
        self.writes = 0
        super().__init__(*a, **k)

    def __setitem__(self, k, v) -> None:
        self.writes += 1
        super().__setitem__(k, v)


# ---- 3. Herdar para reaproveitar vaza a interface -----------------------------
class StackByInheritance(list):
    def push(self, x) -> None:
        self.append(x)

    def pop_top(self):
        return self.pop()


class Stack:
    """Pilha por composição: só expõe o que uma pilha promete."""

    def __init__(self) -> None:
        self._items: list[object] = []

    def push(self, x: object) -> None:
        self._items.append(x)

    def pop(self) -> object:
        return self._items.pop()

    def peek(self) -> object:
        return self._items[-1]

    def __len__(self) -> int:
        return len(self._items)


# ---- 4. Cadeias para medir o custo da profundidade ----------------------------
class _Root:
    def work(self) -> int:
        return 1


def make_chain(depth: int):
    """Versão correta: cada nível fecha sobre o próprio tipo (sem depender do mro do filho)."""
    cls: type = _Root
    for _ in range(depth):
        parent = cls

        def work(self, _p=parent):
            return _p.work(self) + 1

        cls = type("L", (parent,), {"work": work})
    return cls()


def inherited_only(depth: int):
    """`depth` níveis sem sobrescrever: o método está só na raiz."""
    cls: type = _Root
    for _ in range(depth):
        cls = type("L", (cls,), {})
    return cls()


class _Leaf:
    def work(self) -> int:
        return 1


class _Wrap:
    def __init__(self, inner) -> None:
        self._inner = inner

    def work(self) -> int:
        return self._inner.work() + 1


def wrap_chain(depth: int):
    o = _Leaf()
    for _ in range(depth):
        o = _Wrap(o)
    return o
