"""Padrão 3 de system design: tarefas longas.

Fila de jobs com: resposta imediata (id), status consultável, visibility timeout (reentrega se o worker morre),
tentativas com recuo exponencial e fila de mortos, e idempotência por chave.
"""
from __future__ import annotations

import itertools
import threading


class JobStore:
    def __init__(self, max_attempts: int = 3, visibility_s: float = 30.0, backoff_base_s: float = 1.0) -> None:
        self._jobs: dict[int, dict] = {}
        self._keys: dict[str, int] = {}
        self._ids = itertools.count(1)
        self._lock = threading.Lock()
        self.max_attempts, self.visibility_s, self.backoff_base_s = max_attempts, visibility_s, backoff_base_s

    def submit(self, payload, key: str | None = None) -> int:
        """Devolve na hora com o id. A mesma `key` não cria um segundo job."""
        with self._lock:
            if key is not None and key in self._keys:
                return self._keys[key]
            jid = next(self._ids)
            self._jobs[jid] = {"payload": payload, "status": "pending", "attempts": 0, "available_at": 0.0, "locked_until": 0.0, "result": None}
            if key is not None:
                self._keys[key] = jid
            return jid

    def claim(self, now: float) -> tuple[int, dict] | None:
        """Pega um job pronto. Um job `running` cujo prazo venceu (worker morreu) volta a ser elegível."""
        with self._lock:
            for jid, j in self._jobs.items():
                ready = j["status"] == "pending" and j["available_at"] <= now
                expired = j["status"] == "running" and j["locked_until"] <= now
                if ready or expired:
                    j["status"], j["attempts"], j["locked_until"] = "running", j["attempts"] + 1, now + self.visibility_s
                    return jid, dict(j)
        return None

    def heartbeat(self, jid: int, now: float) -> None:
        with self._lock:
            self._jobs[jid]["locked_until"] = now + self.visibility_s

    def complete(self, jid: int, result) -> None:
        with self._lock:
            j = self._jobs[jid]
            if j["status"] == "running":
                j["status"], j["result"] = "done", result

    def fail(self, jid: int, now: float) -> str:
        with self._lock:
            j = self._jobs[jid]
            if j["attempts"] >= self.max_attempts:
                j["status"] = "dead"
            else:
                j["status"] = "pending"
                j["available_at"] = now + self.backoff_base_s * (2 ** (j["attempts"] - 1))   # 1, 2, 4, ... vezes a base
            return j["status"]

    def status(self, jid: int) -> dict:
        with self._lock:
            j = self._jobs[jid]
            return {"status": j["status"], "attempts": j["attempts"], "result": j["result"]}

    def counts(self) -> dict[str, int]:
        with self._lock:
            c: dict[str, int] = {}
            for j in self._jobs.values():
                c[j["status"]] = c.get(j["status"], 0) + 1
            return c


def worker_step(store: JobStore, handler, now: float) -> bool:
    """Um passo de worker: pega, processa, confirma ou falha. Devolve False se não havia job."""
    got = store.claim(now)
    if got is None:
        return False
    jid, job = got
    try:
        store.complete(jid, handler(job["payload"]))
    except Exception:
        store.fail(jid, now)
    return True


def cpu_job(x: int, rounds: int = 3000) -> int:
    """Trabalho que usa CPU (para comparar threads e processos)."""
    import hashlib
    h = x.to_bytes(8, "little")
    for _ in range(rounds):
        h = hashlib.sha256(h).digest()
    return h[0]
