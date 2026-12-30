"""Padrão 5 de system design: arquivos grandes.

Mecanismos: URL assinada com expiração (HMAC), upload em streaming contra upload em memória,
e upload em partes que pode ser retomado.
"""
from __future__ import annotations

import hashlib
import hmac
import http.client
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


# ---- URL assinada ---------------------------------------------------------------------------------------------------------------------
def sign_url(path: str, expires_at: int, secret: bytes) -> str:
    sig = hmac.new(secret, f"{path}|{expires_at}".encode(), hashlib.sha256).hexdigest()
    return f"{path}?expires={expires_at}&sig={sig}"


def verify_url(url: str, secret: bytes, now: int) -> bool:
    try:
        path, query = url.split("?", 1)
        params = dict(p.split("=", 1) for p in query.split("&"))
        expires, sig = int(params["expires"]), params["sig"]
    except (ValueError, KeyError):
        return False
    good = hmac.new(secret, f"{path}|{expires}".encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig, good) and now <= expires


# ---- Servidor de upload: em memória ou em streaming -----------------------------------------------------------------------------------
def serve_upload(mode: str):
    """mode = 'memoria' lê o corpo inteiro; 'streaming' lê em pedaços de 1 MB e só guarda o hash."""
    result = {"sha256": None, "bytes": 0}

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def do_POST(self):
            n = int(self.headers["Content-Length"])
            h = hashlib.sha256()
            if mode == "memoria":
                body = self.rfile.read(n)
                h.update(body)
            else:
                left = n
                while left:
                    chunk = self.rfile.read(min(1 << 20, left))
                    h.update(chunk)
                    left -= len(chunk)
            result["sha256"], result["bytes"] = h.hexdigest(), n
            self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"127.0.0.1:{srv.server_address[1]}", result


def post_stream(host: str, total: int, piece: int = 1 << 20) -> str:
    """Envia `total` bytes sem montar o corpo na memória do cliente. Devolve o sha256 esperado."""
    h = hashlib.sha256()
    block = b"x" * piece
    conn = http.client.HTTPConnection(host, timeout=60)
    conn.putrequest("POST", "/upload")
    conn.putheader("Content-Length", str(total))
    conn.endheaders()
    sent = 0
    while sent < total:
        part = block[: min(piece, total - sent)]
        conn.send(part)
        h.update(part)
        sent += len(part)
    conn.getresponse().read()
    conn.close()
    return h.hexdigest()


# ---- Upload em partes que pode ser retomado ---------------------------------------------------------------------------------------------
class ChunkStore:
    """Do lado do servidor: guarda as partes recebidas, indexadas pelo número."""

    def __init__(self) -> None:
        self.parts: dict[int, bytes] = {}

    def put(self, index: int, data: bytes, sha256: str) -> None:
        if hashlib.sha256(data).hexdigest() != sha256:
            raise ValueError("checksum mismatch")
        self.parts[index] = data

    def missing(self, total_parts: int) -> list[int]:
        return [i for i in range(total_parts) if i not in self.parts]

    def assemble(self, total_parts: int) -> bytes:
        return b"".join(self.parts[i] for i in range(total_parts))


class Flaky(Exception):
    pass


def upload_whole(data: bytes, fail_at_byte: int | None, store: dict) -> int:
    """Sem partes: se a conexão cai, recomeça do zero. Devolve os bytes enviados no total."""
    sent = 0
    for attempt in range(2):
        limit = fail_at_byte if (attempt == 0 and fail_at_byte is not None) else len(data)
        sent += min(limit, len(data))
        if limit >= len(data):
            store["data"] = data
            return sent
    raise AssertionError


def upload_resumable(data: bytes, part_size: int, fail_at_byte: int | None, srv: ChunkStore) -> int:
    """Em partes: depois da falha, pergunta ao servidor o que falta e envia só isso."""
    parts = [data[i:i + part_size] for i in range(0, len(data), part_size)]
    sent = 0
    failed = False
    for i, p in enumerate(parts):
        if fail_at_byte is not None and not failed and sent + len(p) > fail_at_byte:
            sent += max(0, fail_at_byte - sent)         # a conexão caiu no meio desta parte
            failed = True
            break
        srv.put(i, p, hashlib.sha256(p).hexdigest())
        sent += len(p)
    for i in srv.missing(len(parts)):                   # retomada: só o que falta
        p = parts[i]
        srv.put(i, p, hashlib.sha256(p).hexdigest())
        sent += len(p)
    return sent
