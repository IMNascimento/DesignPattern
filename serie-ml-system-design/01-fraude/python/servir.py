"""Servidor de pontuação: K processos disputando a mesma porta (SO_REUSEPORT), cada um com o modelo carregado.
Uso: python servir.py <porta> <processos> <modelo.json> [limiar]
É um servidor mínimo (http.server), para medir o piso de custo de HTTP + JSON + modelo. Frameworks reais têm outro custo."""
import json
import multiprocessing as mp
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np


def worker(port: int, model_path: str, threshold: float):
    import xgboost as xgb
    booster = xgb.Booster(model_file=model_path)
    booster.set_param({"nthread": 1})

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        disable_nagle_algorithm = True

        def log_message(self, *a):
            pass

        def do_POST(self):
            n = int(self.headers["Content-Length"])
            feats = json.loads(self.rfile.read(n))["features"]
            score = float(booster.inplace_predict(np.asarray([feats], dtype=np.float32))[0])
            body = json.dumps({"score": score, "decision": "review" if score >= threshold else "approve"}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    class S(ThreadingHTTPServer):
        allow_reuse_port = True
        daemon_threads = True

    S(("127.0.0.1", port), H).serve_forever()


if __name__ == "__main__":
    port, k, model = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    thr = float(sys.argv[4]) if len(sys.argv) > 4 else 0.5
    ps = [mp.Process(target=worker, args=(port, model, thr)) for _ in range(k)]
    [p.start() for p in ps]
    [p.join() for p in ps]
