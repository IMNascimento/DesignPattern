"""Padrão 1 de system design: escalar leituras.

Mecanismos reproduzidos: índice, conexão reaproveitada, cache-aside com LRU, proteção contra
stampede (single-flight) e réplica de leitura com atraso de replicação.
"""
from __future__ import annotations

import random
import sqlite3
import threading
import time
from collections import OrderedDict


# ---- Banco de URLs curtas -----------------------------------------------------------------------------------------
def make_urls_db(path: str, n: int, index: bool) -> None:
    db = sqlite3.connect(path)
    db.execute("drop table if exists urls")
    db.execute("create table urls (code text, url text)")
    db.executemany("insert into urls values (?, ?)", ((f"c{i:07d}", f"https://example.com/{i}") for i in range(n)))
    if index:
        db.execute("create index ix_code on urls(code)")
    db.commit()
    db.close()


def lookup(conn: sqlite3.Connection, code: str):
    row = conn.execute("select url from urls where code = ?", (code,)).fetchone()
    return row[0] if row else None


def query_plan(conn: sqlite3.Connection, code: str) -> str:
    return " | ".join(r[3] for r in conn.execute("explain query plan select url from urls where code = ?", (code,)))


# ---- Cache-aside com LRU -------------------------------------------------------------------------------------------------
class CacheAside:
    def __init__(self, capacity: int) -> None:
        self._d: OrderedDict[str, object] = OrderedDict()
        self._cap = capacity
        self.hits = self.misses = 0

    def get(self, key: str, loader):
        if key in self._d:
            self._d.move_to_end(key)
            self.hits += 1
            return self._d[key]
        self.misses += 1
        value = loader(key)
        self._d[key] = value
        if len(self._d) > self._cap:
            self._d.popitem(last=False)
        return value

    def invalidate(self, key: str) -> None:
        self._d.pop(key, None)


class SingleFlightCache:
    """Várias requisições para a mesma chave ausente esperam uma só carga (evita o stampede)."""

    def __init__(self) -> None:
        self._d: dict[str, object] = {}
        self._locks: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()

    def get(self, key: str, loader):
        if key in self._d:
            return self._d[key]
        with self._guard:
            lock = self._locks.setdefault(key, threading.Lock())
        with lock:
            if key not in self._d:
                self._d[key] = loader(key)
            return self._d[key]


class NaiveCache:
    def __init__(self) -> None:
        self._d: dict[str, object] = {}

    def get(self, key: str, loader):
        if key in self._d:
            return self._d[key]
        value = loader(key)
        self._d[key] = value
        return value


def zipf_keys(n_keys: int, n_samples: int, s: float = 1.1, seed: int = 1) -> list[str]:
    rnd = random.Random(seed)
    weights = [1 / (i ** s) for i in range(1, n_keys + 1)]
    return [f"c{k - 1:07d}" for k in rnd.choices(range(1, n_keys + 1), weights=weights, k=n_samples)]


# ---- Réplica de leitura com atraso de replicação ---------------------------------------------------------------------------
class ReplicatedStore:
    def __init__(self, lag_s: float) -> None:
        self.primary: dict[str, str] = {}
        self.replica: dict[str, str] = {}
        self._lag = lag_s

    def write(self, key: str, value: str) -> None:
        self.primary[key] = value
        threading.Timer(self._lag, lambda: self.replica.__setitem__(key, value)).start()

    def read_primary(self, key: str):
        return self.primary.get(key)

    def read_replica(self, key: str):
        return self.replica.get(key)


class StickyReader:
    """Lê da réplica, exceto durante `window_s` depois de uma escrita do próprio usuário (lê o que acabou de escrever)."""

    def __init__(self, store: ReplicatedStore, window_s: float) -> None:
        self._s, self._w = store, window_s
        self._last_write: dict[str, float] = {}

    def write(self, user: str, key: str, value: str) -> None:
        self._last_write[user] = time.monotonic()
        self._s.write(key, value)

    def read(self, user: str, key: str):
        if time.monotonic() - self._last_write.get(user, -1e9) < self._w:
            return self._s.read_primary(key)
        return self._s.read_replica(key)
