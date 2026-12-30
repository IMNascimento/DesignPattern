"""Servidor de OCR com fila limitada: POST /jobs (202 + id, ou 429 se a fila encheu), GET /jobs/<id>?wait=1 (espera ate 20 s), GET /metricas.

Uso: python servir.py [--porta 8765] [--procs 4] [--motor rapidocr] [--disp cpu] [--fila 64] [--dpi 150]
"""
import argparse
import json
import multiprocessing as mp
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pipeline

JOBS, LOCK = {}, threading.Lock()
EST = {"aceitos": 0, "rejeitados": 0, "prontos": 0, "paginas": 0, "erros": 0}


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _json(self, cod, obj):
        b = json.dumps(obj).encode()
        self.send_response(cod)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def log_message(self, *a):
        pass

    def do_POST(self):
        corpo = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        with LOCK:
            if sum(1 for j in JOBS.values() if j["status"] == "fila") >= self.server.fila_max:
                EST["rejeitados"] += 1
                return self._json(429, {"erro": "fila cheia"})
            jid = uuid.uuid4().hex
            JOBS[jid] = {"status": "fila", "ev": threading.Event(), "t0": time.time()}
            EST["aceitos"] += 1
        nome = self.headers.get("X-Nome", "arquivo.png")

        def fim(r):
            with LOCK:
                JOBS[jid].update(status="pronto", paginas=r["n"], vias=r["vias"], ms_total=r["ms_total"])
                EST["prontos"] += 1
                EST["paginas"] += r["n"]
            JOBS[jid]["ev"].set()

        def erro(e):
            with LOCK:
                JOBS[jid]["status"] = "erro"
                JOBS[jid]["erro"] = repr(e)
                EST["erros"] += 1
            JOBS[jid]["ev"].set()

        self.server.pool.apply_async(pipeline.processar, ((nome, corpo),), callback=fim, error_callback=erro)
        self._json(202, {"id": jid})

    def do_GET(self):
        if self.path.startswith("/metricas"):
            with LOCK:
                return self._json(200, {**EST, "na_fila": sum(1 for j in JOBS.values() if j["status"] == "fila")})
        jid = self.path.split("/jobs/")[-1].split("?")[0]
        j = JOBS.get(jid)
        if not j:
            return self._json(404, {"erro": "id desconhecido"})
        if "wait=1" in self.path:
            j["ev"].wait(20)
        self._json(200, {k: v for k, v in j.items() if k not in ("ev", "t0")})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--porta", type=int, default=8765)
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--motor", default="rapidocr")
    ap.add_argument("--disp", default="cpu")
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--fila", type=int, default=64)
    ap.add_argument("--dpi", type=int, default=150)
    a = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", a.porta), H)
    srv.fila_max = a.fila
    srv.pool = mp.get_context("spawn").Pool(a.procs, pipeline.iniciar_worker, (a.motor, a.disp, a.threads, None, a.dpi, None, True))
    print("pronto", flush=True)
    srv.serve_forever()
