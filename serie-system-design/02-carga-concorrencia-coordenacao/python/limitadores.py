"""Rate limiting: quatro algoritmos para decidir se uma requisição passa.

Todos recebem o relógio por parâmetro (`now`), o que permite testar com tempo virtual e medir sem esperar.
Cada instância guarda o estado de UMA chave (um cliente); um limitador real teria um dicionário chave -> instância.
Todos têm trava interna, para uso com threads.
"""
from __future__ import annotations

import threading
from collections import deque


class FixedWindow:
    """Janela fixa: um contador por janela de `window_s` segundos. Barato, mas deixa passar 2x o limite na virada."""

    def __init__(self, limit: int, window_s: float = 1.0) -> None:
        self.limit, self.window_s = limit, window_s
        self._start, self._count = 0.0, 0
        self._lock = threading.Lock()

    def allow(self, now: float) -> bool:
        with self._lock:
            start = (now // self.window_s) * self.window_s
            if start != self._start:
                self._start, self._count = start, 0
            if self._count < self.limit:
                self._count += 1
                return True
            return False


class SlidingWindowLog:
    """Janela deslizante com registro: guarda o instante de cada requisição aceita. Exato, mas custa memória por requisição."""

    def __init__(self, limit: int, window_s: float = 1.0) -> None:
        self.limit, self.window_s = limit, window_s
        self._log: deque[float] = deque()
        self._lock = threading.Lock()

    def allow(self, now: float) -> bool:
        with self._lock:
            while self._log and self._log[0] <= now - self.window_s:
                self._log.popleft()
            if len(self._log) < self.limit:
                self._log.append(now)
                return True
            return False


class SlidingWindowCounter:
    """Janela deslizante com dois contadores: estima a janela atual somando a anterior, ponderada pelo quanto dela ainda cabe."""

    def __init__(self, limit: int, window_s: float = 1.0) -> None:
        self.limit, self.window_s = limit, window_s
        self._start, self._cur, self._prev = 0.0, 0, 0
        self._lock = threading.Lock()

    def allow(self, now: float) -> bool:
        with self._lock:
            start = (now // self.window_s) * self.window_s
            if start != self._start:
                self._prev = self._cur if start - self._start == self.window_s else 0
                self._start, self._cur = start, 0
            weight = 1.0 - (now - start) / self.window_s
            if self._cur + self._prev * weight < self.limit:
                self._cur += 1
                return True
            return False


class TokenBucket:
    """Balde de fichas: `rate` fichas por segundo, até `capacity` guardadas. Aceita rajada de até `capacity`, depois o ritmo."""

    def __init__(self, rate: float, capacity: float) -> None:
        self.rate, self.capacity = rate, capacity
        self._tokens, self._last = capacity, None
        self._lock = threading.Lock()

    def allow(self, now: float, cost: float = 1.0) -> bool:
        with self._lock:
            if self._last is not None:
                self._tokens = min(self.capacity, self._tokens + (now - self._last) * self.rate)
            self._last = now
            if self._tokens >= cost:
                self._tokens -= cost
                return True
            return False


def max_in_any_window(times: list[float], window_s: float) -> int:
    """Maior número de instantes (ordenados) dentro de qualquer intervalo de `window_s` segundos."""
    best, j = 0, 0
    for i, t in enumerate(times):
        while times[j] <= t - window_s:
            j += 1
        best = max(best, i - j + 1)
    return best
