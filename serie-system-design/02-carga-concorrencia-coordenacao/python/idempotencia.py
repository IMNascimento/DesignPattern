"""Chave de idempotência em uma API de pagamento simulada.

O servidor guarda, por chave, a impressão digital do corpo e a resposta original. Repetir a chave devolve a MESMA resposta
sem cobrar de novo. A mesma chave com outro corpo é um erro do cliente. Enquanto a primeira requisição ainda está em
andamento, as repetidas recebem 409 (o cliente tenta de novo depois).
"""
from __future__ import annotations

import hashlib
import itertools
import json
import random
import threading
import time


class PaymentAPI:
    def __init__(self, use_keys: bool = True, ttl_s: float = 24 * 3600, work_s: float = 0.0, clock=time.monotonic) -> None:
        self.use_keys, self.ttl_s, self.work_s, self._clock = use_keys, ttl_s, work_s, clock
        self._store: dict[str, dict] = {}
        self._lock = threading.Lock()
        self._ids = itertools.count(1)
        self.charges: list[dict] = []          # o "extrato": cada cobrança de verdade
        self.replays = 0

    def _fingerprint(self, body: dict) -> str:
        return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()

    def charge(self, body: dict, key: str | None = None) -> tuple[int, dict]:
        """Devolve (status HTTP, resposta). Sem chave (ou com `use_keys=False`), toda chamada cobra."""
        if not (self.use_keys and key):
            return 200, self._do_charge(body)
        fp, now = self._fingerprint(body), self._clock()
        with self._lock:                       # verificar e registrar é UMA operação (em SQL: INSERT com chave única)
            rec = self._store.get(key)
            if rec is not None and now - rec["at"] >= self.ttl_s:
                rec = None                     # a chave expirou: vale como nova
            if rec is not None:
                if rec["fp"] != fp:
                    return 422, {"erro": "a chave já foi usada com outro corpo"}
                if rec["response"] is None:
                    return 409, {"erro": "requisição com esta chave ainda em andamento"}
                self.replays += 1
                return rec["status"], rec["response"]
            self._store[key] = {"fp": fp, "at": now, "response": None, "status": 0}
        try:
            response = self._do_charge(body)
        except Exception:
            with self._lock:
                del self._store[key]           # falha antes de cobrar: a chave volta a ficar livre
            raise
        with self._lock:
            self._store[key].update(response=response, status=200)
        return 200, response

    def _do_charge(self, body: dict) -> dict:
        if self.work_s:
            time.sleep(self.work_s)
        charge = {"id": f"ch_{next(self._ids)}", "valor": body["valor"], "cliente": body["cliente"]}
        self.charges.append(charge)
        return charge


def run_clients(api: PaymentAPI, payments: int, p_request_lost: float, p_response_lost: float, max_attempts: int,
                use_key: bool, seed: int = 1) -> dict:
    """Cada pagamento lógico é tentado até `max_attempts` vezes. Em cada tentativa o pedido pode se perder antes de chegar,
    ou a resposta pode se perder na volta (o cliente só vê um timeout). Perdas sorteadas com semente fixa (modelo)."""
    rnd = random.Random(seed)
    confirmed = unknown = 0
    for p in range(payments):
        body = {"cliente": f"c{p}", "valor": 100}
        key = f"pagamento-{p}" if use_key else None
        known = False
        for _ in range(max_attempts):
            if rnd.random() < p_request_lost:
                continue
            status, resp = api.charge(body, key)
            if rnd.random() < p_response_lost:
                continue
            known = True
            break
        confirmed += known
        unknown += not known
    per_client: dict[str, int] = {}
    for c in api.charges:
        per_client[c["cliente"]] = per_client.get(c["cliente"], 0) + 1
    return {"pagamentos": payments, "cobrancas": len(api.charges), "cobrancas_duplicadas": len(api.charges) - len(per_client),
            "clientes_cobrados_mais_de_uma_vez": sum(1 for n in per_client.values() if n > 1),
            "cliente_nao_soube_o_resultado": unknown, "repeticoes_atendidas_pela_chave": api.replays}
