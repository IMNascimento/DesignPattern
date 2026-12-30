"""Motor de filas com processos workers: jobs (arquivo, trecho) -> ASR [-> diarização] -> resultado.

Modos:
  asr       : workers só transcrevem (palavras com timestamps).
  completo  : cada worker faz extração, ASR, diarização e junção em sequência.
  diar      : workers só de diarização (CPU).
  separado  : workers de ASR (GPU) alimentam workers de diarização (CPU) por uma segunda fila.
Cada worker carrega seu modelo uma vez e só então libera a barreira (carga fora da medição).
"""
from __future__ import annotations

import multiprocessing as mp
import os
import threading
import time
from dataclasses import asdict

import psutil

from comum import SR
from pipeline import Config


def _worker(papel: str, cfg_d: dict, q_in, q_out, barreira, aquecer: str | None):
    import diar as dmod
    import pipeline as pl

    cfg = Config(**cfg_d)
    tr = pl.Transcritor(cfg) if papel in ("asr", "completo") else None
    sd = dmod.criar(cfg.diar_threads, cfg.num_locutores, cfg.limiar, shift=cfg.diar_shift) if papel in ("diar", "completo", "diar_solo") else None
    if aquecer:
        a = pl.extrair_audio(aquecer, 0, 20)
        if tr:
            tr.palavras(a)
        if sd:
            dmod.diarizar(sd, a)
    barreira.wait()
    while True:
        item = q_in.get()
        if item is None:
            break
        if isinstance(item, dict) and "ok" in item:  # erro vindo da etapa anterior: repassa
            q_out.put(item)
            continue
        t_ini = time.time()
        job = item[0] if papel == "diar" else item
        try:
            if papel == "diar":
                job, pal, tempos = item
                audio = pl.extrair_audio(job["caminho"], job.get("inicio", 0), job.get("dur"))
            else:
                pal, tempos = None, {}
                t0 = time.perf_counter()
                audio = pl.extrair_audio(job["caminho"], job.get("inicio", 0), job.get("dur"))
                tempos["extracao"] = time.perf_counter() - t0
            if papel in ("asr", "completo"):
                t0 = time.perf_counter()
                pal = tr.palavras(audio)
                tempos["asr"] = time.perf_counter() - t0
            if papel in ("diar", "completo", "diar_solo"):
                t0 = time.perf_counter()
                dseg = dmod.diarizar(sd, audio)
                tempos["diarizacao"] = time.perf_counter() - t0
                seg = None
                if papel != "diar_solo":
                    t0 = time.perf_counter()
                    seg = pl.juntar(pal, dseg)
                    tempos["juncao"] = time.perf_counter() - t0
            else:
                seg = None
            if papel == "asr" and q_out is not None and job.get("encaminhar"):
                q_out.put((job, pal, tempos))
                continue
            res = {"id": job["id"], "audio_s": len(audio) / SR, "tempos": tempos, "pid": os.getpid(), "t_ini": t_ini,
                   "t_fim": time.time(), "palavras": len(pal or []), "segmentos": len(seg) if seg is not None else None, "ok": True}
            if job.get("devolver"):
                res["saida"] = seg
        except Exception as e:  # arquivo ruim não derruba o worker
            res = {"id": job["id"], "ok": False, "erro": f"{type(e).__name__}: {str(e)[:200]}", "pid": os.getpid(), "t_fim": time.time()}
        q_out.put(res)


class Motor:
    def __init__(self, cfg: Config, modo: str, n_asr: int, n_diar: int = 0, aquecer: str | None = None):
        self.cfg, self.modo, self.n_asr, self.n_diar, self.aquecer = cfg, modo, n_asr, n_diar, aquecer
        self.ctx = mp.get_context("spawn")
        self.q_jobs = self.ctx.Queue()
        self.q_diar = self.ctx.Queue() if modo == "separado" else None
        self.q_done = self.ctx.Queue()
        self.procs: list = []

    def iniciar(self, timeout: float = 150.0):
        papel = {"asr": "asr", "completo": "completo", "separado": "asr", "diar": "diar_solo"}[self.modo]
        n = self.n_asr + (self.n_diar if self.modo == "separado" else 0)
        self.barreira = self.ctx.Barrier(n + 1)
        d = asdict(self.cfg)
        for _ in range(self.n_asr):
            q_out = self.q_diar if self.modo == "separado" else self.q_done
            self.procs.append(self.ctx.Process(target=_worker, args=(papel, d, self.q_jobs, q_out, self.barreira, self.aquecer), daemon=True))
        if self.modo == "separado":
            for _ in range(self.n_diar):
                self.procs.append(self.ctx.Process(target=_worker, args=("diar", d, self.q_diar, self.q_done, self.barreira, self.aquecer), daemon=True))
        for p in self.procs:
            p.start()
        self.barreira.wait(timeout)

    def enviar(self, job: dict):
        if self.modo == "separado":
            job = dict(job, encaminhar=True)
        self.q_jobs.put(job)

    def resultado(self, timeout: float | None = None) -> dict:
        return self.q_done.get(timeout=timeout)

    def pids(self) -> list[int]:
        return [p.pid for p in self.procs]

    def parar(self):
        for _ in range(self.n_asr):
            self.q_jobs.put(None)
        if self.q_diar is not None:
            for _ in range(self.n_diar):
                self.q_diar.put(None)
        for p in self.procs:
            p.join(timeout=30)
            if p.is_alive():
                p.terminate()


class MonitorRss:
    """Soma o RSS dos processos filhos (psutil) e guarda o pico."""

    def __init__(self, pids: list[int], intervalo: float = 0.5):
        self.pids, self.intervalo, self.pico, self.por_proc = pids, intervalo, 0.0, 0.0
        self._ev = threading.Event()
        self._t = threading.Thread(target=self._loop, daemon=True)

    def _loop(self):
        procs = [psutil.Process(p) for p in self.pids]
        while not self._ev.is_set():
            tot, mx = 0, 0
            for p in procs:
                try:
                    r = p.memory_info().rss
                    tot += r
                    mx = max(mx, r)
                except psutil.Error:
                    pass
            self.pico = max(self.pico, tot / 1e6)
            self.por_proc = max(self.por_proc, mx / 1e6)
            self._ev.wait(self.intervalo)

    def __enter__(self):
        self._t.start()
        return self

    def __exit__(self, *a):
        self._ev.set()
        self._t.join()
