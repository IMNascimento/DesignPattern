"""Artigo 2 da série de arquitetura: monólito contra serviços, com falhas parciais reais.

Três serviços (pagamento, estoque) com estado próprio, que podem ser chamados
- em processo (chamada de método), ou
- por HTTP de verdade em localhost (http.server + http.client), com falhas injetadas:
    refuse        recusa antes de agir (409)
    crash_before  cai antes de agir (nada mudou)
    crash_after   age e cai antes de responder (o efeito existe, o chamador não sabe)
    slow          age, mas demora mais que o timeout do chamador
"""
from __future__ import annotations

import http.client
import json
import socket
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Refused(Exception):
    """O serviço recusou o pedido (regra de negócio). Nada foi alterado."""


class Unavailable(Exception):
    """Sem resposta: timeout, conexão caída ou erro 5xx. O efeito pode ou não ter acontecido."""


# ---- Serviços (cada um com o seu estado) -----------------------------------------------------
class Payment:
    def __init__(self) -> None:
        self.charges: dict[int, int] = {}        # order_id -> centavos
        self.refunds: list[int] = []
        self.fault: str | None = None
        self.calls = 0
        self._keys: set[str] = set()

    def charge(self, order_id: int, cents: int, key: str | None = None) -> str:
        self.calls += 1
        if key and key in self._keys:
            return "already-charged"
        self.charges[order_id] = self.charges.get(order_id, 0) + cents
        if key:
            self._keys.add(key)
        return "charged"

    def refund(self, order_id: int) -> str:
        self.calls += 1
        if order_id in self.charges and order_id not in self.refunds:
            self.refunds.append(order_id)
        return "refunded"

    def net(self, order_id: int) -> int:
        return 0 if order_id in self.refunds else self.charges.get(order_id, 0)


class Inventory:
    def __init__(self, stock: dict[str, int]) -> None:
        self.stock = dict(stock)
        self.reservations: dict[int, tuple[str, int]] = {}
        self.fault: str | None = None
        self.calls = 0
        self.reserve_effects = 0                 # quantas vezes o estoque foi de fato baixado
        self._keys: set[str] = set()

    def reserve(self, order_id: int, sku: str, qty: int, key: str | None = None) -> str:
        self.calls += 1
        if key and key in self._keys:
            return "already-reserved"
        if self.stock.get(sku, 0) < qty:
            raise Refused(f"out of stock: {sku}")
        self.stock[sku] -= qty
        self.reserve_effects += 1
        self.reservations[order_id] = (sku, qty)
        if key:
            self._keys.add(key)
        return "reserved"

    def status(self, order_id: int) -> str:
        return "reserved" if order_id in self.reservations else "none"


# ---- Transportes -----------------------------------------------------------------------------------
class Local:
    """Chamada em processo: sem rede, sem serialização, sem falha parcial (só exceção)."""

    def __init__(self, service) -> None:
        self._s = service

    def call(self, method: str, **kw):
        return getattr(self._s, method)(**kw)


def serve(service, slow_seconds: float = 0.3):
    """Sobe o serviço em HTTP (localhost, porta livre). Devolve (servidor, URL)."""

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        disable_nagle_algorithm = True

        def log_message(self, *a):
            pass

        def do_POST(self):
            n = int(self.headers.get("Content-Length", 0))
            kw = json.loads(self.rfile.read(n) or b"{}")
            method = self.path.strip("/")
            fm = getattr(service, "fault_methods", None)
            fault = service.fault if (fm is None or method in fm) else None
            if fault == "refuse":
                return self._send(409, {"error": "refused"})
            if fault == "crash_before":
                return self._send(500, {"error": "crashed"})
            try:
                result = getattr(service, method)(**kw)
            except Refused as e:
                return self._send(409, {"error": str(e)})
            if fault == "crash_after":          # o efeito aconteceu; a resposta nunca sai
                self.close_connection = True
                self.connection.close()
                return
            if fault == "slow":
                time.sleep(slow_seconds)
            self._send(200, {"result": result})

        def _send(self, code, obj):
            body = json.dumps(obj).encode()
            try:
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"127.0.0.1:{srv.server_address[1]}"


class Http:
    def __init__(self, host: str, timeout: float = 0.1, keepalive: bool = True, nodelay: bool = True) -> None:
        self._host, self._timeout, self._keep, self._nodelay = host, timeout, keepalive, nodelay
        self._conn: http.client.HTTPConnection | None = None

    def call(self, method: str, **kw):
        try:
            if self._conn is None or not self._keep:
                self._conn = http.client.HTTPConnection(self._host, timeout=self._timeout)
                self._conn.connect()
                if self._nodelay:
                    self._conn.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            body = json.dumps(kw)
            self._conn.request("POST", f"/{method}", body, {"Content-Type": "application/json"})
            r = self._conn.getresponse()
            data = json.loads(r.read())
        except (OSError, http.client.HTTPException):
            self._conn = None
            raise Unavailable(f"{method}: no response") from None
        if r.status == 409:
            raise Refused(data.get("error", ""))
        if r.status >= 500:
            raise Unavailable(f"{method}: {r.status}")
        return data["result"]

    def close(self):
        if self._conn:
            self._conn.close()
            self._conn = None


# ---- Monólito: uma transação resolve --------------------------------------------------------------
class Monolith:
    def __init__(self, stock: dict[str, int]) -> None:
        self.db = sqlite3.connect(":memory:", isolation_level=None)
        self.db.execute("create table stock (sku text primary key, qty integer)")
        self.db.execute("create table payments (order_id integer primary key, cents integer)")
        self.db.execute("create table reservations (order_id integer primary key, sku text, qty integer)")
        for k, v in stock.items():
            self.db.execute("insert into stock values (?, ?)", (k, v))

    def checkout(self, order_id: int, sku: str, qty: int, cents: int) -> str:
        self.db.execute("begin")
        try:
            self.db.execute("insert into payments values (?, ?)", (order_id, cents))
            cur = self.db.execute("update stock set qty = qty - ? where sku = ? and qty >= ?", (qty, sku, qty))
            if cur.rowcount == 0:
                raise Refused(f"out of stock: {sku}")
            self.db.execute("insert into reservations values (?, ?, ?)", (order_id, sku, qty))
            self.db.execute("commit")
            return "ok"
        except Exception:
            self.db.execute("rollback")
            raise

    def count(self, table: str) -> int:
        return self.db.execute(f"select count(*) from {table}").fetchone()[0]


# ---- Orquestrações de checkout com serviços separados ----------------------------------------------
def checkout_ingenuo(pay, inv, order_id, sku, qty, cents) -> str:
    """Cobra e depois reserva. Se a reserva falha, a cobrança já saiu."""
    pay.call("charge", order_id=order_id, cents=cents)
    inv.call("reserve", order_id=order_id, sku=sku, qty=qty)
    return "ok"


def checkout_com_compensacao(pay, inv, order_id, sku, qty, cents, compensations: list) -> str:
    """Saga: se a reserva é recusada, estorna. Se o estorno também falha, registra para tentar depois."""
    pay.call("charge", order_id=order_id, cents=cents, key=f"charge-{order_id}")
    try:
        inv.call("reserve", order_id=order_id, sku=sku, qty=qty, key=f"reserve-{order_id}")
        return "ok"
    except Refused:
        outcome = "refused"
    except Unavailable:
        # estado incerto: o estoque pode ter sido reservado. Pergunta antes de decidir.
        try:
            if inv.call("status", order_id=order_id) == "reserved":
                return "ok"
            outcome = "not-reserved"
        except Unavailable:
            compensations.append(("unknown", order_id))      # nem a consulta respondeu: fila de reconciliação
            return "pending"
    try:
        pay.call("refund", order_id=order_id)
    except Unavailable:
        compensations.append(("refund", order_id))            # a compensação também pode falhar
        return "pending"
    return outcome


def reserve_com_retry(inv, order_id, sku, qty, key=None, tries=3) -> str:
    last = None
    for _ in range(tries):
        try:
            return inv.call("reserve", order_id=order_id, sku=sku, qty=qty, **({"key": key} if key else {}))
        except Unavailable as e:
            last = e
    raise last
