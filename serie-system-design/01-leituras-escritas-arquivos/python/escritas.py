"""Padrão 2 de system design: escalar escritas.

Mecanismos: lote (batch), sharding por chave com chave quente, fila com e sem limite (backpressure)
e agregação local antes de gravar.
"""
from __future__ import annotations

import queue
import random
import sqlite3
import threading
import time
import zlib
from collections import Counter


# ---- Lote ---------------------------------------------------------------------------------------------------------------
def open_events_db(path: str) -> sqlite3.Connection:
    db = sqlite3.connect(path, isolation_level=None)
    db.execute("drop table if exists events")
    db.execute("create table events (id integer, kind text)")
    return db


def insert_in_batches(db: sqlite3.Connection, rows: list[tuple], batch: int) -> None:
    """Uma transação (um commit, um fsync) por lote."""
    for i in range(0, len(rows), batch):
        db.execute("begin")
        db.executemany("insert into events values (?, ?)", rows[i:i + batch])
        db.execute("commit")


# ---- Sharding ---------------------------------------------------------------------------------------------------------------
def shard_of(key: str, n: int) -> int:
    return zlib.crc32(key.encode()) % n


def shard_loads(keys: list[str], n: int, salt: int = 0, hot: set[str] | None = None, seed: int = 3) -> list[int]:
    """Quantas escritas cada shard recebe. Com `salt` > 0, as chaves quentes ganham um sufixo aleatório (e viram `salt` subchaves)."""
    rnd = random.Random(seed)
    loads = [0] * n
    for k in keys:
        if salt and hot and k in hot:
            k = f"{k}#{rnd.randrange(salt)}"
        loads[shard_of(k, n)] += 1
    return loads


def imbalance(loads: list[int]) -> float:
    """Maior carga dividida pela média: 1,0 é perfeito."""
    return max(loads) / (sum(loads) / len(loads))


def skewed_keys(n_keys: int, n_samples: int, s: float = 1.3, seed: int = 1) -> list[str]:
    rnd = random.Random(seed)
    weights = [1 / (i ** s) for i in range(1, n_keys + 1)]
    return [f"user{k}" for k in rnd.choices(range(1, n_keys + 1), weights=weights, k=n_samples)]


# ---- Fila com e sem limite -----------------------------------------------------------------------------------------------------
def run_producer_consumer(maxsize: int, producer_rate: int, consumer_rate: int, seconds: float = 1.0) -> dict:
    """O produtor é mais rápido que o consumidor. Devolve a profundidade máxima da fila e quantos itens o produtor conseguiu enviar."""
    q: queue.Queue = queue.Queue(maxsize=maxsize)
    stop = threading.Event()
    stats = {"max_depth": 0, "produced": 0, "consumed": 0}

    def producer():
        gap = 1 / producer_rate
        while not stop.is_set():
            try:
                q.put(1, timeout=0.05)
            except queue.Full:
                continue
            stats["produced"] += 1
            stats["max_depth"] = max(stats["max_depth"], q.qsize())
            time.sleep(gap)

    def consumer():
        gap = 1 / consumer_rate
        while not stop.is_set():
            try:
                q.get(timeout=0.05)
            except queue.Empty:
                continue
            stats["consumed"] += 1
            time.sleep(gap)

    ts = [threading.Thread(target=producer), threading.Thread(target=consumer)]
    [t.start() for t in ts]
    time.sleep(seconds)
    stop.set()
    [t.join() for t in ts]
    return stats


# ---- Agregação local antes de gravar --------------------------------------------------------------------------------------------
def count_per_event(db: sqlite3.Connection, keys: list[str]) -> None:
    db.execute("begin")
    for k in keys:
        db.execute("insert into counters values (?, 1) on conflict(k) do update set n = n + 1", (k,))
    db.execute("commit")


def count_aggregated(db: sqlite3.Connection, keys: list[str], flush_every: int) -> int:
    """Soma na memória e grava um UPSERT por chave a cada `flush_every` eventos. Devolve quantas gravações fez."""
    writes = 0
    local: Counter = Counter()
    db.execute("begin")
    for i, k in enumerate(keys, 1):
        local[k] += 1
        if i % flush_every == 0 or i == len(keys):
            for key, n in local.items():
                db.execute("insert into counters values (?, ?) on conflict(k) do update set n = n + ?", (key, n, n))
                writes += 1
            local.clear()
    db.execute("commit")
    return writes
