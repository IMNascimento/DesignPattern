"""Utilidades comuns: caminhos, normalização de texto, WER, DER, monitor de GPU e resultados.

Tudo que é medido grava em ``resultados.json`` (uma chave por experimento).
"""
from __future__ import annotations

import fcntl
import json
import os
import platform
import re
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
HOME_ML = Path.home() / ".cache" / "mlsd"
LIBRI = HOME_ML / "audio" / "libri" / "LibriSpeech" / "test-clean"
DADOS = HOME_ML / "dados"
HF_CACHE = HOME_ML / "modelos" / "hf"
SEG_DIR = HOME_ML / "modelos" / "seg"
EMB_ONNX = HOME_ML / "modelos" / "emb.onnx"
RESULTADOS = AQUI / "resultados.json"
SR = 16000


# ---------------------------------------------------------------- texto e WER
def normalizar(texto: str) -> str:
    """Minúsculas, sem pontuação (apóstrofo mantido), espaços simples."""
    texto = texto.lower()
    texto = re.sub(r"[^a-z0-9' ]+", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


def wer(ref: str, hip: str) -> float:
    """Taxa de erro de palavras (jiwer) após ``normalizar``."""
    import jiwer

    r, h = normalizar(ref), normalizar(hip)
    if not r:
        return 0.0 if not h else 1.0
    return float(jiwer.wer(r, h if h else "<vazio>"))


# ---------------------------------------------------------------- DER
Segmento = tuple[float, float, str]  # início, fim, locutor


def _matriz(segs: list[Segmento], n_frames: int, passo: float):
    nomes = sorted({s[2] for s in segs})
    idx = {n: i for i, n in enumerate(nomes)}
    m = np.zeros((max(len(nomes), 1), n_frames), dtype=bool)
    for ini, fim, loc in segs:
        a = int(round(ini / passo))
        b = int(round(fim / passo))
        m[idx[loc], max(a, 0) : min(b, n_frames)] = True
    return nomes, m


def der(ref: list[Segmento], hip: list[Segmento], passo: float = 0.01, colar: float = 0.0) -> dict:
    """DER por frames de ``passo`` s, mapeamento ótimo de locutores (Hungarian).

    ``colar``: frames a menos de ``colar`` s de uma fronteira da referência são ignorados.
    Retorna taxas sobre a fala de referência: perdida, falso alarme, confusão e total.
    """
    from scipy.optimize import linear_sum_assignment

    fim = max([s[1] for s in ref] + [s[1] for s in hip] + [passo])
    n = int(np.ceil(fim / passo)) + 1
    nr, mr = _matriz(ref, n, passo)
    nh, mh = _matriz(hip, n, passo)
    valido = np.ones(n, dtype=bool)
    if colar > 0:
        k = int(round(colar / passo))
        for ini, fi, _ in ref:
            for b in (int(round(ini / passo)), int(round(fi / passo))):
                valido[max(b - k, 0) : b + k + 1] = False
    mr = mr[:, valido]
    mh = mh[:, valido]
    if not ref:
        return {"total_s": 0.0, "perdida": 0.0, "falso_alarme": 0.0, "confusao": 0.0, "der": 0.0}
    co = mr.astype(np.int64) @ mh.astype(np.int64).T
    ri, hi = linear_sum_assignment(-co)
    mapa = {int(r): int(h) for r, h in zip(ri, hi)}
    nref = mr.sum(axis=0)
    nhip = mh.sum(axis=0)
    certos = np.zeros(mr.shape[1], dtype=np.int64)
    for r, h in mapa.items():
        if r < len(nr) and h < len(nh):
            certos += (mr[r] & mh[h]).astype(np.int64)
    perdida = np.maximum(nref - nhip, 0).sum()
    falso = np.maximum(nhip - nref, 0).sum()
    conf = (np.minimum(nref, nhip) - certos).sum()
    total = nref.sum()
    t = float(total) * passo
    if total == 0:
        return {"total_s": 0.0, "perdida": 0.0, "falso_alarme": 0.0, "confusao": 0.0, "der": 0.0}
    return {
        "total_s": t,
        "perdida": float(perdida / total),
        "falso_alarme": float(falso / total),
        "confusao": float(conf / total),
        "der": float((perdida + falso + conf) / total),
    }


def rttm_linhas(nome: str, segs: list[Segmento]) -> list[str]:
    return [
        f"SPEAKER {nome} 1 {ini:.3f} {fim - ini:.3f} <NA> <NA> {loc} <NA> <NA>"
        for ini, fim, loc in sorted(segs)
    ]


def ler_rttm(caminho: Path) -> list[Segmento]:
    segs = []
    for linha in Path(caminho).read_text().splitlines():
        p = linha.split()
        if len(p) >= 8 and p[0] == "SPEAKER":
            ini, dur = float(p[3]), float(p[4])
            segs.append((ini, ini + dur, p[7]))
    return segs


# ---------------------------------------------------------------- estatística
def percentil(valores: list[float], p: float) -> float:
    """Percentil por interpolação linear (p em 0..100)."""
    if not valores:
        return 0.0
    v = sorted(valores)
    k = (len(v) - 1) * p / 100.0
    a = int(np.floor(k))
    b = int(np.ceil(k))
    return v[a] + (v[b] - v[a]) * (k - a)


# ---------------------------------------------------------------- GPU
def nvidia(campos: str) -> list[float]:
    out = subprocess.run(
        ["nvidia-smi", f"--query-gpu={campos}", "--format=csv,noheader,nounits"],
        capture_output=True, text=True, check=True,
    ).stdout.strip().splitlines()[0]
    return [float(x) for x in out.split(",")]


class MonitorGpu:
    """Amostra memória usada (MiB), potência (W) e utilização (%) a cada ``intervalo`` s."""

    def __init__(self, intervalo: float = 0.25):
        self.intervalo = intervalo
        self.amostras: list[tuple[float, float, float, float]] = []
        self._parar = threading.Event()
        self._t = threading.Thread(target=self._loop, daemon=True)
        self.base_mib = 0.0

    def _loop(self):
        while not self._parar.is_set():
            try:
                mem, pot, util = nvidia("memory.used,power.draw,utilization.gpu")
                self.amostras.append((time.time(), mem, pot, util))
            except Exception:
                pass
            self._parar.wait(self.intervalo)

    def __enter__(self):
        self.base_mib = nvidia("memory.used")[0]
        self._t.start()
        return self

    def __exit__(self, *a):
        self._parar.set()
        self._t.join()

    def resumo(self) -> dict:
        if not self.amostras:
            return {}
        mem = [a[1] for a in self.amostras]
        pot = [a[2] for a in self.amostras]
        util = [a[3] for a in self.amostras]
        return {
            "vram_base_mib": self.base_mib,
            "vram_pico_mib": max(mem),
            "vram_pico_acima_da_base_mib": max(mem) - self.base_mib,
            "potencia_media_w": float(np.mean(pot)),
            "potencia_max_w": max(pot),
            "utilizacao_media_pct": float(np.mean(util)),
            "amostras": len(mem),
        }


# ---------------------------------------------------------------- ambiente
def maquina() -> dict:
    import importlib.metadata as md

    def v(p):
        try:
            return md.version(p)
        except Exception:
            return None

    cpu = ""
    for linha in Path("/proc/cpuinfo").read_text().splitlines():
        if linha.startswith("model name"):
            cpu = linha.split(":", 1)[1].strip()
            break
    gpu = subprocess.run(
        ["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
        capture_output=True, text=True,
    ).stdout.strip()
    mem = [l for l in Path("/proc/meminfo").read_text().splitlines() if l.startswith("MemTotal")][0]
    return {
        "cpu": cpu,
        "nucleos_logicos": os.cpu_count(),
        "ram_gb": round(int(mem.split()[1]) / 1024 / 1024, 1),
        "gpu": gpu,
        "so": platform.platform(),
        "python": platform.python_version(),
        "pacotes": {p: v(p) for p in ["faster-whisper", "ctranslate2", "sherpa_onnx", "jiwer", "numpy", "scipy", "soundfile", "av", "psutil", "torch"]},
        "ffmpeg": subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.splitlines()[0],
        "load_average": list(os.getloadavg()),
    }


def salvar(chave: str, valor) -> None:
    """Atualiza ``resultados.json`` com ``chave`` (com trava de arquivo)."""
    with open(AQUI / ".resultados.lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        dados = json.loads(RESULTADOS.read_text()) if RESULTADOS.exists() else {}
        dados[chave] = valor
        RESULTADOS.write_text(json.dumps(dados, indent=1, ensure_ascii=False))


def carregar() -> dict:
    return json.loads(RESULTADOS.read_text())


@dataclass
class Arquivo:
    nome: str
    wav: Path
    duracao: float
    ref_segs: list[Segmento]
    ref_texto: str
