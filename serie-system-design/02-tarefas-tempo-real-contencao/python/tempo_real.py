"""Padrão 4 de system design: atualizações em tempo real.

Servidor HTTP de verdade (localhost) com três formas de o cliente saber de um evento novo:
polling, long polling e SSE (Server-Sent Events). E o problema de vários servidores (pub/sub).
"""
from __future__ import annotations

import http.client
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class EventLog:
    def __init__(self) -> None:
        self.events: list[dict] = []
        self.cond = threading.Condition()
        self.requests = {"poll": 0, "longpoll": 0, "sse": 0}

    def publish(self, payload) -> None:
        with self.cond:
            self.events.append({"id": len(self.events) + 1, "t": time.perf_counter(), "data": payload})
            self.cond.notify_all()

    def after(self, since: int) -> list[dict]:
        return [e for e in self.events if e["id"] > since]


def serve(log: EventLog):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        disable_nagle_algorithm = True

        def log_message(self, *a):
            pass

        def _json(self, obj):
            body = json.dumps(obj).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path, _, q = self.path.partition("?")
            since = int(dict(p.split("=") for p in q.split("&")).get("since", 0)) if q else 0
            if path == "/poll":
                log.requests["poll"] += 1
                return self._json(log.after(since))
            if path == "/longpoll":
                log.requests["longpoll"] += 1
                with log.cond:
                    log.cond.wait_for(lambda: log.after(since), timeout=5)
                    return self._json(log.after(since))
            if path == "/sse":
                log.requests["sse"] += 1
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                last = since
                try:
                    while True:
                        with log.cond:
                            log.cond.wait_for(lambda: log.after(last), timeout=1)
                            new = log.after(last)
                        for e in new:
                            self.wfile.write(f"id: {e['id']}\ndata: {json.dumps(e)}\n\n".encode())
                            self.wfile.flush()
                            last = e["id"]
                except (BrokenPipeError, ConnectionResetError):
                    return

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"127.0.0.1:{srv.server_address[1]}"


# ---- clientes: cada um devolve a latência de entrega (s) de cada evento ----------------------------------------------------------
def client_poll(host: str, interval_s: float, n_events: int, out: list, stop: threading.Event):
    conn, since = http.client.HTTPConnection(host, timeout=10), 0
    while len(out) < n_events and not stop.is_set():
        conn.request("GET", f"/poll?since={since}")
        for e in json.loads(conn.getresponse().read()):
            out.append(time.perf_counter() - e["t"])
            since = e["id"]
        time.sleep(interval_s)


def client_longpoll(host: str, n_events: int, out: list, stop: threading.Event):
    conn, since = http.client.HTTPConnection(host, timeout=10), 0
    while len(out) < n_events and not stop.is_set():
        conn.request("GET", f"/longpoll?since={since}")
        for e in json.loads(conn.getresponse().read()):
            out.append(time.perf_counter() - e["t"])
            since = e["id"]


def client_sse(host: str, n_events: int, out: list, stop: threading.Event):
    conn = http.client.HTTPConnection(host, timeout=10)
    conn.request("GET", "/sse")
    resp = conn.getresponse()
    while len(out) < n_events and not stop.is_set():
        line = resp.readline()
        if line.startswith(b"data: "):
            out.append(time.perf_counter() - json.loads(line[6:])["t"])
    conn.close()


# ---- vários servidores: o evento publicado em B precisa chegar ao cliente conectado em A ------------------------------------------------------------
class Broker:
    def __init__(self) -> None:
        self._subs: list = []

    def subscribe(self, fn) -> None:
        self._subs.append(fn)

    def publish(self, msg) -> int:
        for fn in self._subs:
            fn(msg)
        return len(self._subs)


class ChatServer:
    def __init__(self, name: str, broker: Broker | None = None) -> None:
        self.name, self.clients, self._broker = name, {}, broker
        if broker:
            broker.subscribe(self._deliver)

    def connect(self, user: str) -> list:
        self.clients[user] = inbox = []
        return inbox

    def _deliver(self, msg) -> None:
        for inbox in self.clients.values():
            inbox.append(msg)

    def send(self, msg) -> None:
        if self._broker:
            self._broker.publish(msg)      # todos os servidores recebem, inclusive este
        else:
            self._deliver(msg)             # sem broker, só quem está neste servidor
