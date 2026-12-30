"""Timeouts, retry com recuo e circuit breaker.

O breaker e o retry recebem o relógio e o `sleep` por parâmetro, para testar e medir em tempo virtual.
O timeout, ao contrário, é medido com um servidor HTTP de verdade em localhost.
"""
from __future__ import annotations

import heapq
import http.client
import random
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class CircuitOpen(Exception):
    """O breaker está aberto: a chamada nem chegou ao serviço."""


class CircuitBreaker:
    """Três estados. FECHADO: tudo passa e as falhas seguidas são contadas. ABERTO: nada passa até `reset_timeout_s`.
    MEIO-ABERTO: deixa passar UMA sonda; se der certo, fecha; se falhar, abre de novo."""

    def __init__(self, failure_threshold: int = 5, reset_timeout_s: float = 5.0) -> None:
        self.failure_threshold, self.reset_timeout_s = failure_threshold, reset_timeout_s
        self.state, self._fails, self._opened_at, self._probing = "closed", 0, 0.0, False
        self._lock = threading.Lock()

    def call(self, fn, now: float):
        with self._lock:
            if self.state == "open":
                if now - self._opened_at < self.reset_timeout_s:
                    raise CircuitOpen
                self.state, self._probing = "half_open", False
            if self.state == "half_open":
                if self._probing:
                    raise CircuitOpen                      # só uma sonda por vez
                self._probing = True
        try:
            result = fn()
        except CircuitOpen:
            raise
        except Exception:
            with self._lock:
                self._fails += 1
                if self.state == "half_open" or self._fails >= self.failure_threshold:
                    self.state, self._opened_at, self._probing = "open", now, False
            raise
        with self._lock:
            self.state, self._fails, self._probing = "closed", 0, False
        return result


def retry(fn, attempts: int, base_s: float = 0.1, cap_s: float = 10.0, jitter: bool = True,
          sleep=time.sleep, rnd: random.Random | None = None):
    """Tenta até `attempts` vezes. Entre as tentativas espera base * 2^k (até `cap_s`); com `jitter`, sorteia de 0 até esse valor."""
    rnd = rnd or random.Random()
    for k in range(attempts):
        try:
            return fn()
        except Exception:
            if k == attempts - 1:
                raise
            d = min(cap_s, base_s * 2 ** k)
            sleep(rnd.uniform(0, d) if jitter else d)


# ---- simulação do serviço que cai (tempo virtual) -------------------------------------------------------------------------------
def simulate_outage(mode: str, down_from: float = 10.0, down_to: float = 40.0, total_s: float = 60.0, rate_per_s: float = 20.0,
                    threshold: int = 5, reset_s: float = 5.0, attempts: int = 3) -> dict:
    """Um cliente manda `rate_per_s` requisições por segundo a um serviço que fica fora do ar entre `down_from` e `down_to`.

    `mode`: "nada" (uma chamada por requisição), "retry" (até `attempts` chamadas imediatas) ou "breaker" (breaker na frente).
    Simplificação: a chamada falha ou dá certo no instante em que é feita (o tempo de espera do timeout não entra no relógio)."""
    calls = {"total": 0, "durante_a_queda": 0}
    clock = {"t": 0.0}

    def service():
        calls["total"] += 1
        if down_from <= clock["t"] < down_to:
            calls["durante_a_queda"] += 1
            raise ConnectionError
        return "ok"

    br = CircuitBreaker(threshold, reset_s)
    ok = fail = failed_fast = 0
    first_ok_after = None
    n = int(total_s * rate_per_s)
    for i in range(n):
        clock["t"] = i / rate_per_s
        try:
            if mode == "breaker":
                br.call(service, clock["t"])
            elif mode == "retry":
                retry(service, attempts, sleep=lambda s: None)
            else:
                service()
            ok += 1
            if clock["t"] >= down_to and first_ok_after is None:
                first_ok_after = clock["t"]
        except CircuitOpen:
            failed_fast += 1
        except Exception:
            fail += 1
    return {"requisicoes": n, "chamadas_ao_servico": calls["total"], "chamadas_durante_a_queda": calls["durante_a_queda"],
            "sucessos": ok, "falhas_lentas": fail, "falhas_rapidas": failed_fast,
            "recuperacao_s": None if first_ok_after is None else first_ok_after - down_to}


def layered_calls(layers: int, attempts: int) -> int:
    """Chamadas que um serviço morto recebe por requisição do usuário quando CADA camada repete `attempts` vezes."""
    count = [0]

    def dead():
        count[0] += 1
        raise ConnectionError

    fn = dead
    for _ in range(layers):
        fn = (lambda inner: lambda: retry(inner, attempts, sleep=lambda s: None))(fn)
    try:
        fn()
    except Exception:
        pass
    return count[0]


# ---- tempestade de retries (tempo virtual) ----------------------------------------------------------------------------------------------
def retry_storm(strategy: str, clients: int = 500, capacity_per_slot: int = 50, slot_s: float = 0.1, seed: int = 1) -> dict:
    """`clients` chegam juntos a um servidor que atende `capacity_per_slot` requisições por intervalo de `slot_s` e recusa o resto.
    `strategy`: "fixo" (tenta de novo após `slot_s`, sem recuo) ou "recuo" (exponencial com jitter completo, base `slot_s`, teto 10 s)."""
    rnd = random.Random(seed)
    heap = [(rnd.uniform(0, 0.01), c, 0) for c in range(clients)]
    heapq.heapify(heap)
    used: dict[int, int] = {}
    total, last_ok = 0, 0.0
    while heap:
        t, c, k = heapq.heappop(heap)
        slot = int(t / slot_s)
        total += 1
        if used.get(slot, 0) < capacity_per_slot:
            used[slot] = used.get(slot, 0) + 1
            last_ok = t
        else:
            d = slot_s if strategy == "fixo" else rnd.uniform(0, min(10.0, slot_s * 2 ** k))   # jitter completo
            heapq.heappush(heap, (t + d, c, k + 1))
    return {"requisicoes_totais": total, "recusadas": total - clients, "tempo_ate_atender_todos_s": last_ok}


# ---- timeout de verdade (HTTP em localhost) -----------------------------------------------------------------------------------------------
def serve_slow(delay_s: float):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def do_GET(self):
            time.sleep(delay_s)
            try:
                self.send_response(200)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"ok")
            except (BrokenPipeError, ConnectionResetError):
                pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"127.0.0.1:{srv.server_address[1]}"


def call_with_timeout(host: str, timeout_s: float) -> bool:
    c = http.client.HTTPConnection(host, timeout=timeout_s)
    try:
        c.request("GET", "/")
        c.getresponse().read()
        return True
    except (TimeoutError, OSError):
        return False
    finally:
        c.close()
