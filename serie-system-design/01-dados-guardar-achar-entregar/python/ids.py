"""Geração de IDs: autoincremento (no banco), UUIDv4, UUIDv7 (ordenável por tempo) e snowflake."""
from __future__ import annotations

import os
import threading
import time
import uuid

EPOCH_MS = 1_704_067_200_000          # 2024-01-01T00:00:00Z: época própria, para caber em 41 bits por décadas
WORKER_BITS, SEQ_BITS = 10, 12


class Snowflake:
    """64 bits: 41 de milissegundos desde EPOCH_MS, 10 de worker, 12 de sequência (4.096 IDs por ms por worker).
    Seguro entre threads. Se o relógio andar para trás, espera até alcançar o último instante usado."""

    def __init__(self, worker: int, clock_ms=lambda: int(time.time() * 1000), sleep=time.sleep) -> None:
        if not 0 <= worker < (1 << WORKER_BITS):
            raise ValueError("worker fora de 0..1023")
        self._worker, self._clock, self._sleep = worker, clock_ms, sleep
        self._last = -1
        self._seq = 0
        self._lock = threading.Lock()

    def next(self) -> int:
        with self._lock:
            now = self._clock()
            while now < self._last:                    # relógio voltou
                self._sleep((self._last - now) / 1000)
                now = self._clock()
            if now == self._last:
                self._seq = (self._seq + 1) & ((1 << SEQ_BITS) - 1)
                if self._seq == 0:                     # 4.096 IDs neste ms: espera o próximo
                    while now <= self._last:
                        now = self._clock()
            else:
                self._seq = 0
            self._last = now
            return ((now - EPOCH_MS) << (WORKER_BITS + SEQ_BITS)) | (self._worker << SEQ_BITS) | self._seq


def snowflake_parts(i: int) -> tuple[int, int, int]:
    """(milissegundos desde a época, worker, sequência)."""
    return i >> (WORKER_BITS + SEQ_BITS), (i >> SEQ_BITS) & ((1 << WORKER_BITS) - 1), i & ((1 << SEQ_BITS) - 1)


def uuid7(now_ms: int | None = None) -> uuid.UUID:
    """UUIDv7 (RFC 9562): 48 bits de milissegundos Unix, versão 7, variante 10 e 74 bits aleatórios.
    Dentro do mesmo milissegundo a ordem é aleatória (não há contador)."""
    ms = int(time.time() * 1000) if now_ms is None else now_ms
    rand = int.from_bytes(os.urandom(10), "big")
    n = (ms & ((1 << 48) - 1)) << 80
    n |= 0x7 << 76
    n |= ((rand >> 68) & 0xFFF) << 64
    n |= 0b10 << 62
    n |= rand & ((1 << 62) - 1)
    return uuid.UUID(int=n)
