"""Mede um motor de OCR: vazao (paginas/s), latencia, CER/WER, RSS, VRAM e potencia da GPU.

Uso (sempre sob flock): python medir_motor.py <motor> <cpu|gpu> --tarefas img:ruido:12 [--procs 1] [--threads 1] [--lote N]
                                                [--repete 1] [--saida nome]
Tarefas (varias, separadas por virgula): img:<perfil>:<N> (PNG das N primeiras paginas) ou pdf:<digital|escaneado|misto>:<dpi>:<N> (rasteriza e le).
Cada processo carrega o motor uma vez e faz 1 aquecimento fora do relogio; o relogio parte quando todos estao prontos.
"""
import argparse
import multiprocessing as mp
import os
import statistics
import subprocess
import threading
import time

import numpy as np
import psutil
from PIL import Image

import avaliacao
import pdfs
from comum import DADOS, manifesto, salvar

_M = {}


def _init(motor, disp, threads, lote, barreira, aquecer):
    import pymupdf
    from motores import MOTORES
    _M["m"] = MOTORES[motor](disp, threads, lote)
    _M["docs"] = {}
    _M["pymupdf"] = pymupdf
    _M["m"].ler(_carregar(aquecer)[0])
    barreira.wait()


def _carregar(t):
    """-> (array RGB, segundos de decodificacao/rasterizacao)."""
    t0 = time.perf_counter()
    if t[0] == "img":
        a = np.asarray(Image.open(t[1]).convert("RGB"))
    else:
        docs = _M.setdefault("docs", {})
        if t[1] not in docs:
            import pymupdf
            docs[t[1]] = pymupdf.open(t[1])
        a = pdfs.rasterizar(docs[t[1]][t[2]], t[3])
    return a, time.perf_counter() - t0


def _tarefa(t):
    a, t_dec = _carregar(t)
    t0 = time.perf_counter()
    caixas = _M["m"].ler(a)
    t_ocr = time.perf_counter() - t0
    return {"dec": t_dec, "ocr": t_ocr, "texto": avaliacao.ordenar_leitura(caixas), "conf": _M["m"].conf, "pid": os.getpid()}


def montar_tarefas(spec, man):
    p = spec.split(":")
    if p[0] == "img":
        perfil, n = p[1], int(p[2])
        pgs = man["paginas"][:n]
        return [("img", str(DADOS / "paginas" / q["arquivos"][perfil]["png"])) for q in pgs], [q["ref"] for q in pgs], [q["lingua"] for q in pgs]
    nome, dpi, n = p[1], int(p[2]), int(p[3])
    info = man["pdfs"][nome]
    refs = [r for r in info["refs"][:n]]
    ling = [man["paginas"][i]["lingua"] if nome != "digital" and nome != "misto" else ("en" if i % 2 == 0 else "pt") for i in range(n)]
    return [("pdf", str(DADOS / info["arquivo"]), i, dpi) for i in range(n)], refs, ling


class Monitor(threading.Thread):
    def __init__(self, pid):
        super().__init__(daemon=True)
        self.pid, self.parar = pid, threading.Event()
        self.rss_pico = self.vram_pico = 0
        self.pot, self.util = [], []

    def run(self):
        proc = psutil.Process(self.pid)
        while not self.parar.is_set():
            try:
                ps = [proc] + proc.children(recursive=True)
                rss = sum(p.memory_info().rss for p in ps if p.is_running())
                self.rss_pico = max(self.rss_pico, rss)
                pids = {str(p.pid) for p in ps}
                o = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"], capture_output=True, text=True).stdout
                v = sum(int(l.split(",")[1]) for l in o.strip().splitlines() if l.split(",")[0].strip() in pids)
                self.vram_pico = max(self.vram_pico, v)
                g = subprocess.run(["nvidia-smi", "--query-gpu=power.draw,utilization.gpu", "--format=csv,noheader,nounits"], capture_output=True, text=True).stdout
                pw, ut = [float(x) for x in g.strip().split(",")]
                self.pot.append(pw)
                self.util.append(ut)
            except (psutil.Error, ValueError, IndexError):
                pass
            self.parar.wait(0.3)


def executar(motor, disp, specs, procs=1, threads=1, lote=None, repete=1):
    """Carrega o motor uma vez por processo e mede cada spec em sequencia (relogio, monitor e CER por spec)."""
    man = manifesto()
    plano = [montar_tarefas(sp, man) for sp in specs]
    ctx = mp.get_context("spawn")
    barreira = ctx.Barrier(procs + 1)
    pool = ctx.Pool(procs, _init, (motor, disp, threads, lote, barreira, plano[0][0][0]))
    barreira.wait()
    saidas = []
    for spec, (tarefas, refs, ling) in zip(specs, plano):
        mon = Monitor(os.getpid())
        mon.start()
        time.sleep(0.5)
        psutil.cpu_percent(interval=None)
        t0 = time.perf_counter()
        res = pool.map(_tarefa, tarefas * repete, chunksize=1)
        dur = time.perf_counter() - t0
        cpu_uso = psutil.cpu_percent(interval=None)
        mon.parar.set()
        mon.join()
        n = len(tarefas) * repete
        primeira = res[:len(tarefas)]
        cer, wer = avaliacao.cer_wer(refs, [r["texto"] for r in primeira])
        por_lingua = {}
        for l in ("en", "pt"):
            idx = [i for i, x in enumerate(ling) if x == l]
            if idx:
                c, w = avaliacao.cer_wer([refs[i] for i in idx], [primeira[i]["texto"] for i in idx])
                por_lingua[l] = {"cer": c, "wer": w, "paginas": len(idx)}
        lat = sorted(r["dec"] + r["ocr"] for r in res)
        q = lambda p: lat[min(len(lat) - 1, int(p * len(lat)))]
        out = {"motor": motor, "dispositivo": disp, "spec": spec, "procs": procs, "threads_por_proc": threads, "lote": lote,
               "paginas": n, "duracao_s": dur, "pag_s": n / dur, "lat_p50_s": q(0.5), "lat_p95_s": q(0.95),
               "ocr_medio_s": statistics.mean(r["ocr"] for r in res), "decod_ou_raster_medio_s": statistics.mean(r["dec"] for r in res),
               "cer": cer, "wer": wer, "por_lingua": por_lingua, "rss_pico_mb": mon.rss_pico / 2**20, "vram_pico_mb": mon.vram_pico,
               "potencia_media_w": statistics.mean(mon.pot) if mon.pot else None, "potencia_pico_w": max(mon.pot) if mon.pot else None,
               "gpu_util_media": statistics.mean(mon.util) if mon.util else None, "cpu_pct_total_medio": cpu_uso,
               "hipoteses": [r["texto"] for r in primeira], "confs": [r["conf"] for r in primeira]}
        saidas.append(out)
        print(f"  {motor} {disp} p{procs} t{threads} lote={lote} {spec}: {out['pag_s']:.2f} pag/s, CER {cer:.4f}, WER {wer:.4f}, "
              f"VRAM {out['vram_pico_mb']} MB, RSS {out['rss_pico_mb']:.0f} MB, load {os.getloadavg()[0]:.1f}", flush=True)
    pool.close()
    pool.join()
    return saidas


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("motor")
    ap.add_argument("dispositivo")
    ap.add_argument("--tarefas", required=True, help="specs separados por virgula")
    ap.add_argument("--procs", type=int, default=1)
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--lote", type=int)
    ap.add_argument("--repete", type=int, default=1)
    ap.add_argument("--saida")
    a = ap.parse_args()
    specs = a.tarefas.split(",")
    rs = executar(a.motor, a.dispositivo, specs, a.procs, a.threads, a.lote, a.repete)
    nome = a.saida or f"{a.motor}_{a.dispositivo}_p{a.procs}_t{a.threads}" + (f"_b{a.lote}" if a.lote else "") + "_" + "_".join(x.replace(":", "-") for x in specs)[:80]
    salvar("m_" + nome, {"resultados": rs})
