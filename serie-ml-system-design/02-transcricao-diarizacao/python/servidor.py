"""Serviço de fila para transcrição + diarização (HTTP simples, workers em processos).

  POST /jobs        {"caminho": "...", "inicio": 0, "dur": 60}  -> 202 {"id": N}  (429 se a fila estiver cheia)
  GET  /jobs/<id>   -> {"estado": "fila|pronto|erro", "audio_s", "tempos", "segmentos"}
  GET  /saude       -> {"pendentes", "concluidos", "falhas", "max_fila"}

Uso: python servidor.py --porta 8765 --modelo small --workers 1 --modo completo
"""
from __future__ import annotations

import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from fila import Motor
from pipeline import Config


class Estado:
    def __init__(self, max_fila: int):
        self.lock = threading.Lock()
        self.proximo = 0
        self.jobs: dict[int, dict] = {}
        self.max_fila = max_fila

    def pendentes(self) -> int:
        return sum(1 for j in self.jobs.values() if j["estado"] == "fila")

    def novo(self) -> int | None:
        with self.lock:
            if self.pendentes() >= self.max_fila:
                return None
            self.proximo += 1
            self.jobs[self.proximo] = {"estado": "fila"}
            return self.proximo

    def concluir(self, res: dict):
        with self.lock:
            j = self.jobs[res["id"]]
            if res["ok"]:
                j.update(estado="pronto", audio_s=res["audio_s"], tempos=res["tempos"], segmentos=res["segmentos"], palavras=res["palavras"])
            else:
                j.update(estado="erro", erro=res["erro"])


def criar_handler(estado: Estado, motor: Motor):
    class H(BaseHTTPRequestHandler):
        def _json(self, codigo: int, obj):
            b = json.dumps(obj).encode()
            self.send_response(codigo)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_POST(self):
            if self.path != "/jobs":
                return self._json(404, {"erro": "rota"})
            n = int(self.headers.get("Content-Length", 0))
            try:
                corpo = json.loads(self.rfile.read(n) or b"{}")
                caminho = corpo["caminho"]
            except Exception:
                return self._json(400, {"erro": "corpo inválido"})
            jid = estado.novo()
            if jid is None:
                return self._json(429, {"erro": "fila cheia"})
            motor.enviar({"id": jid, "caminho": caminho, "inicio": corpo.get("inicio", 0), "dur": corpo.get("dur")})
            self._json(202, {"id": jid})

        def do_GET(self):
            if self.path == "/saude":
                c = sum(1 for j in estado.jobs.values() if j["estado"] == "pronto")
                f = sum(1 for j in estado.jobs.values() if j["estado"] == "erro")
                return self._json(200, {"pendentes": estado.pendentes(), "concluidos": c, "falhas": f, "max_fila": estado.max_fila})
            if self.path.startswith("/jobs/"):
                try:
                    j = estado.jobs[int(self.path.split("/")[2])]
                except (KeyError, ValueError):
                    return self._json(404, {"erro": "job"})
                return self._json(200, j)
            self._json(404, {"erro": "rota"})

        def log_message(self, *a):
            pass

    return H


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--porta", type=int, default=8765)
    ap.add_argument("--modelo", default="small")
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--compute", default="float16")
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--modo", default="completo")
    ap.add_argument("--diar-workers", type=int, default=1)
    ap.add_argument("--diar-threads", type=int, default=4)
    ap.add_argument("--diar-shift", type=float, default=0.25)
    ap.add_argument("--max-fila", type=int, default=200)
    a = ap.parse_args()
    cfg = Config(modelo=a.modelo, device=a.device, compute=a.compute, batch=a.batch, diar_threads=a.diar_threads, diar_shift=a.diar_shift)
    motor = Motor(cfg, a.modo, a.workers, n_diar=a.diar_workers if a.modo == "separado" else 0)
    motor.iniciar()
    estado = Estado(a.max_fila)

    def coletar():
        while True:
            estado.concluir(motor.resultado())

    threading.Thread(target=coletar, daemon=True).start()
    srv = ThreadingHTTPServer(("127.0.0.1", a.porta), criar_handler(estado, motor))
    print("pronto", a.porta, flush=True)
    try:
        srv.serve_forever()
    finally:
        motor.parar()


if __name__ == "__main__":
    main()
