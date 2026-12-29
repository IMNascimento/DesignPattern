"""Composite e Iterator no mesmo domínio: uma árvore de arquivos e pastas.

Composite: arquivo e pasta têm a mesma interface, e a pasta contém nós.
Iterator : percorre a árvore sem expor como ela é guardada.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections import deque
from typing import Iterator, Optional


# -------------------------------------------------------------------- Composite
class Node(ABC):
    def __init__(self, name: str) -> None:
        self.name = name
        self.parent: Optional["Directory"] = None

    @abstractmethod
    def size(self) -> int: ...


class File(Node):
    def __init__(self, name: str, size_bytes: int) -> None:
        super().__init__(name)
        self.size_bytes = size_bytes

    def size(self) -> int:
        return self.size_bytes


class Directory(Node):
    def __init__(self, name: str) -> None:
        super().__init__(name)
        self.children: list[Node] = []

    def add(self, child: Node) -> "Directory":
        child.parent = self
        self.children.append(child)
        return self

    def size(self) -> int:
        """Recursivo: a pasta soma o tamanho dos filhos, sem saber se são arquivos ou pastas."""
        return sum(c.size() for c in self.children)

    def __iter__(self) -> Iterator[Node]:
        return TreeIterator(self)


def size_iterative(root: Node) -> int:
    """O mesmo cálculo sem recursão: uma pilha explícita."""
    total, stack = 0, [root]
    while stack:
        node = stack.pop()
        if isinstance(node, Directory):
            stack.extend(node.children)
        else:
            total += node.size()
    return total


class CachedDirectory(Directory):
    """Guarda o tamanho e invalida os ancestrais quando algo muda."""

    def __init__(self, name: str) -> None:
        super().__init__(name)
        self._size: Optional[int] = None

    def _invalidate(self) -> None:
        node: Optional[Node] = self
        while isinstance(node, CachedDirectory) and node._size is not None:
            node._size = None
            node = node.parent

    def add(self, child: Node) -> "CachedDirectory":
        super().add(child)
        self._invalidate()
        return self

    def size(self) -> int:
        if self._size is None:
            self._size = sum(c.size() for c in self.children)
        return self._size


class CachedFile(File):
    def resize(self, new_size: int) -> None:
        self.size_bytes = new_size
        if isinstance(self.parent, CachedDirectory):
            self.parent._invalidate()


# --------------------------------------------------------------------- Iterator
def walk_recursive(node: Node) -> Iterator[Node]:
    """Gerador recursivo: o mais legível, e o que paga mais em árvores fundas."""
    yield node
    if isinstance(node, Directory):
        for child in node.children:
            yield from walk_recursive(child)


def walk_stack(node: Node) -> Iterator[Node]:
    """A mesma ordem (pré-ordem), com uma pilha explícita e sem recursão."""
    stack = [node]
    while stack:
        n = stack.pop()
        yield n
        if isinstance(n, Directory):
            stack.extend(reversed(n.children))


def walk_bfs(node: Node) -> Iterator[Node]:
    """Em largura, como o ast.walk: fila em vez de pilha."""
    todo = deque([node])
    while todo:
        n = todo.popleft()
        yield n
        if isinstance(n, Directory):
            todo.extend(n.children)


class TreeIterator:
    """O padrão Iterator escrito à mão: objeto com __iter__ e __next__ e estado próprio."""

    def __init__(self, root: Node) -> None:
        self._stack = [root]

    def __iter__(self) -> "TreeIterator":
        return self

    def __next__(self) -> Node:
        if not self._stack:
            raise StopIteration
        n = self._stack.pop()
        if isinstance(n, Directory):
            self._stack.extend(reversed(n.children))
        return n


def find_first(root: Node, predicate) -> Optional[Node]:
    """Preguiçoso: para no primeiro que casar."""
    return next((n for n in walk_stack(root) if predicate(n)), None)


def find_first_eager(root: Node, predicate) -> Optional[Node]:
    """Ansioso: materializa tudo antes de procurar."""
    for n in list(walk_stack(root)):
        if predicate(n):
            return n
    return None


# ---------------------------------------------------------------------- Builders
def make_balanced(depth: int, fanout: int, dir_cls=Directory, file_cls=File) -> Node:
    """Árvore completa: `fanout` filhos por pasta até `depth`; as folhas são arquivos."""
    counter = [0]

    def build(d: int) -> Node:
        counter[0] += 1
        if d == 0:
            return file_cls(f"f{counter[0]}", counter[0] % 100 + 1)
        node = dir_cls(f"d{counter[0]}")
        for _ in range(fanout):
            node.add(build(d - 1))
        return node

    return build(depth)


def make_chain(depth: int, dir_cls=Directory, file_cls=File) -> Node:
    """Árvore degenerada: cada pasta tem uma subpasta e um arquivo, até a profundidade `depth`."""
    root = dir_cls("d0")
    cur = root
    for i in range(1, depth + 1):
        nxt = dir_cls(f"d{i}")
        cur.add(file_cls(f"f{i}", i % 100 + 1))
        cur.add(nxt)
        cur = nxt
    cur.add(file_cls("leaf", 1))
    return root


def count_nodes(root: Node) -> int:
    return sum(1 for _ in walk_stack(root))
