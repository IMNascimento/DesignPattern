"""Balanceamento de carga: simulação de eventos discretos (tempo virtual) com servidores de velocidades diferentes.

É um MODELO: cada servidor atende uma requisição por vez (fila FIFO) com tempo de serviço exponencial de média própria,
e as chegadas seguem um processo de Poisson. Nada aqui usa rede nem o relógio real; a semente fixa torna a execução repetível.
"""
from __future__ import annotations

import bisect
import random
import zlib


def hash_key(key: str, n: int) -> int:
    return zlib.crc32(key.encode()) % n


class Pool:
    """Estado dos servidores: quando cada um fica livre e quando terminam as requisições em andamento."""

    def __init__(self, mean_service_s: list[float]) -> None:
        self.mean = mean_service_s
        self.n = len(mean_service_s)
        self.free_at = [0.0] * self.n
        self.done: list[list[float]] = [[] for _ in range(self.n)]   # instantes de término, em ordem crescente
        self.count = [0] * self.n

    def in_flight(self, i: int, now: float) -> int:
        return len(self.done[i]) - bisect.bisect_right(self.done[i], now)

    def send(self, i: int, now: float, service_s: float) -> float:
        start = max(now, self.free_at[i])
        end = start + service_s
        self.free_at[i] = end
        self.done[i].append(end)
        self.count[i] += 1
        return end - now          # latência: espera na fila + atendimento


def pick(policy: str, pool: Pool, now: float, key: str, seq: int, rnd: random.Random) -> int:
    n = pool.n
    if policy == "round_robin":
        return seq % n
    if policy == "hash":
        return hash_key(key, n)
    loads = [pool.in_flight(i, now) for i in range(n)]
    if policy == "least_connections":
        low = min(loads)
        return rnd.choice([i for i, v in enumerate(loads) if v == low])
    if policy == "two_choices":
        a, b = rnd.sample(range(n), 2)
        return a if loads[a] <= loads[b] else b
    raise ValueError(policy)


def percentile(sorted_vals: list[float], p: float) -> float:
    return sorted_vals[min(len(sorted_vals) - 1, int(p * len(sorted_vals)))]


def simulate(policy: str, mean_service_s: list[float], rate_per_s: float, duration_s: float,
             seed: int, hot_keys: bool = False) -> dict:
    rnd = random.Random(seed)
    pool = Pool(mean_service_s)
    keys = 1000
    weights = [1.0 / (k + 1) for k in range(keys)] if hot_keys else None     # Zipf: a chave 0 é a mais pedida
    t, seq, lat = 0.0, 0, []
    while True:
        t += rnd.expovariate(rate_per_s)
        if t > duration_s:
            break
        k = rnd.choices(range(keys), weights=weights)[0] if hot_keys else rnd.randrange(keys)
        i = pick(policy, pool, t, f"user-{k}", seq, rnd)
        lat.append(pool.send(i, t, rnd.expovariate(1.0 / pool.mean[i])))
        seq += 1
    lat.sort()
    return {"p50_ms": percentile(lat, 0.50) * 1000, "p95_ms": percentile(lat, 0.95) * 1000, "p99_ms": percentile(lat, 0.99) * 1000,
            "requisicoes": len(lat), "parte_por_servidor": [c / len(lat) for c in pool.count]}
