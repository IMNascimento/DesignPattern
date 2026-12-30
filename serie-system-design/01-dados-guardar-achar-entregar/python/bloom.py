"""Bloom filter do zero: m bits, k posições por chave (double hashing a partir de um digest de 128 bits)."""
from __future__ import annotations

import hashlib
import math


def optimal_k(bits_per_key: float) -> int:
    return max(1, round(bits_per_key * math.log(2)))


def theoretical_fpr(n: int, m: int, k: int) -> float:
    """Taxa de falso positivo esperada: (1 - e^(-k n / m))^k."""
    return (1 - math.exp(-k * n / m)) ** k


class BloomFilter:
    def __init__(self, n_expected: int, bits_per_key: float, k: int | None = None) -> None:
        self.m = max(8, int(n_expected * bits_per_key))
        self.k = k if k is not None else optimal_k(bits_per_key)
        self._bits = bytearray((self.m + 7) // 8)
        self.count = 0

    def _positions(self, key: str):
        d = hashlib.blake2b(key.encode(), digest_size=16).digest()
        h1 = int.from_bytes(d[:8], "big")
        h2 = int.from_bytes(d[8:], "big") | 1      # ímpar, para não repetir posições
        for i in range(self.k):
            yield (h1 + i * h2) % self.m

    def add(self, key: str) -> None:
        for p in self._positions(key):
            self._bits[p >> 3] |= 1 << (p & 7)
        self.count += 1

    def __contains__(self, key: str) -> bool:
        return all(self._bits[p >> 3] & (1 << (p & 7)) for p in self._positions(key))

    @property
    def size_bytes(self) -> int:
        return len(self._bits)
