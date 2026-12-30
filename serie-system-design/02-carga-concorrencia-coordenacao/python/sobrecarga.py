"""Backpressure e load shedding: o que acontece quando chega mais do que o sistema atende.

Experimento com threads e relógio de verdade: um produtor oferece `rate` requisições por segundo a `workers` threads que levam
`service_s` cada (um `sleep`, que representa espera de E/S). A fila é ilimitada (`queue.Queue()`) ou limitada com rejeição
(`queue.Queue(maxsize)` e `put_nowait`).
"""
from __future__ import annotations

import queue
import threading
import time


def run(rate: float, duration_s: float, workers: int, service_s: float, max_queue: int | None, deadline_s: float) -> dict:
    q: queue.Queue = queue.Queue(maxsize=max_queue or 0)
    lat: list[float] = []
    lock = threading.Lock()

    def worker():
        while True:
            item = q.get()
            if item is None:
                return
            time.sleep(service_s)
            with lock:
                lat.append(time.perf_counter() - item)

    ts = [threading.Thread(target=worker) for _ in range(workers)]
    [t.start() for t in ts]
    sent = rejected = 0
    t0 = time.perf_counter()
    n = int(rate * duration_s)
    for i in range(n):
        wait = t0 + i / rate - time.perf_counter()
        if wait > 0:
            time.sleep(wait)
        sent += 1
        try:
            q.put_nowait(time.perf_counter())
        except queue.Full:
            rejected += 1
    for _ in ts:
        q.put(None)            # sentinelas: os workers terminam depois de esvaziar a fila
    [t.join() for t in ts]
    lat.sort()
    on_time = sum(1 for x in lat if x <= deadline_s)
    return {"oferecidas": sent, "rejeitadas": rejected, "atendidas": len(lat), "no_prazo": on_time,
            "p50_ms": lat[len(lat) // 2] * 1000, "p99_ms": lat[min(len(lat) - 1, int(len(lat) * 0.99))] * 1000,
            "max_ms": lat[-1] * 1000, "taxa_de_sucesso_no_prazo": on_time / sent}
