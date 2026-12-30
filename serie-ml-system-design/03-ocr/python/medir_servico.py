"""Sobe servir.py e dispara o gerador de carga em TypeScript (carga.ts) com varias conexoes; guarda vazao, latencia e rejeicoes.
Uso (sob flock): python medir_servico.py [--procs 4] [--fila 16] [--motor doctr] [--disp gpu]
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request

from comum import AQUI, DADOS, salvar
from medir_motor import Monitor

ap = argparse.ArgumentParser()
ap.add_argument("--procs", type=int, default=4)
ap.add_argument("--fila", type=int, default=16)
ap.add_argument("--motor", default="doctr")
ap.add_argument("--disp", default="gpu")
ap.add_argument("--conexoes", default="1,4,16,64")
ap.add_argument("--total", type=int, default=40)
ap.add_argument("--saida", default="servico")
a = ap.parse_args()

porta = 8765
srv = subprocess.Popen([sys.executable, str(AQUI / "servir.py"), "--porta", str(porta), "--procs", str(a.procs), "--motor", a.motor, "--disp", a.disp,
                        "--fila", str(a.fila), "--dpi", "150"], stdout=subprocess.PIPE, text=True)
assert srv.stdout.readline().strip() == "pronto"
mon = Monitor(srv.pid)
mon.start()
res = {}
try:
    for c in a.conexoes.split(","):
        m0 = json.load(urllib.request.urlopen(f"http://127.0.0.1:{porta}/metricas"))
        o = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", str(AQUI.parent / "typescript" / "carga.ts"), f"http://127.0.0.1:{porta}",
                            str(DADOS / "carga"), c, str(a.total)], capture_output=True, text=True)
        r = json.loads(o.stdout.strip().splitlines()[-1])
        m1 = json.load(urllib.request.urlopen(f"http://127.0.0.1:{porta}/metricas"))
        r["rejeitados_servidor"] = m1["rejeitados"] - m0["rejeitados"]
        res[c] = r
        print(c, "conexoes:", round(r["paginas_por_s"], 1), "pag/s, p50", round(r["p50_ms"]), "ms, p95", round(r["p95_ms"]), "ms, 429:", r["rejeicoes_429"], flush=True)
finally:
    mon.parar.set()
    srv.terminate()
    srv.wait()
salvar("s_" + a.saida, {"procs": a.procs, "fila_max": a.fila, "motor": a.motor, "disp": a.disp, "arquivos_por_rodada": a.total,
                        "mix_arquivos": sorted(p.name for p in (DADOS / "carga").iterdir()), "por_conexoes": res,
                        "potencia_media_w": sum(mon.pot) / len(mon.pot) if mon.pot else None, "vram_pico_mb": mon.vram_pico, "rss_pico_mb": mon.rss_pico / 2**20})
