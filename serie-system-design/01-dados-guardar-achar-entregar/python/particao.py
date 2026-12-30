"""Particionamento: hash módulo N contra anel de consistent hashing com nós virtuais."""
from __future__ import annotations

import bisect
import hashlib


def h64(s: str) -> int:
    """Hash de 64 bits estável entre execuções (o hash() do Python muda a cada processo)."""
    return int.from_bytes(hashlib.blake2b(s.encode(), digest_size=8).digest(), "big")


def mod_node(key: str, n: int) -> int:
    return h64(key) % n


class HashRing:
    """Anel de consistent hashing. Cada nó ocupa `vnodes` pontos do anel; a chave vai para o primeiro ponto
    no sentido horário (o primeiro com posição maior ou igual à da chave, dando a volta no fim)."""

    def __init__(self, nodes: list[str], vnodes: int) -> None:
        self.vnodes = vnodes
        self._points: list[int] = []
        self._owner: dict[int, str] = {}
        for n in nodes:
            self.add(n)

    def add(self, node: str) -> None:
        for i in range(self.vnodes):
            p = h64(f"{node}#{i}")
            bisect.insort(self._points, p)
            self._owner[p] = node

    def remove(self, node: str) -> None:
        for i in range(self.vnodes):
            p = h64(f"{node}#{i}")
            self._points.remove(p)
            del self._owner[p]

    def get(self, key: str) -> str:
        i = bisect.bisect_left(self._points, h64(key))
        if i == len(self._points):
            i = 0
        return self._owner[self._points[i]]


def fraction_moved(keys: list[str], before, after) -> float:
    """Fração das chaves cujo dono muda entre duas funções de roteamento."""
    return sum(1 for k in keys if before(k) != after(k)) / len(keys)


def loads(keys: list[str], route) -> dict:
    out: dict = {}
    for k in keys:
        o = route(k)
        out[o] = out.get(o, 0) + 1
    return out


def imbalance(counts: dict, n_nodes: int) -> float:
    """Maior carga dividida pela média (média sobre todos os nós, inclusive os que ficaram sem chave)."""
    return max(counts.values()) / (sum(counts.values()) / n_nodes)
