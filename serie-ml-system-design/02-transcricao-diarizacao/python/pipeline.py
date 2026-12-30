"""Pipeline: extração de áudio (ffmpeg) -> ASR com timestamps por palavra -> diarização -> junção.

A junção atribui cada palavra ao locutor com maior sobreposição de tempo; palavra sem
sobreposição vai ao locutor do trecho mais próximo. Saída: segmentos {locutor, inicio, fim, texto}.
"""
from __future__ import annotations

import subprocess
import time
from dataclasses import dataclass, field

import numpy as np

from comum import HF_CACHE, SR, Segmento


def extrair_audio(caminho: str, inicio: float = 0.0, dur: float | None = None) -> np.ndarray:
    """Decodifica qualquer áudio ou vídeo para float32 mono 16 kHz com ffmpeg (descarta o vídeo)."""
    cmd = ["ffmpeg", "-nostdin", "-loglevel", "error"]
    if inicio:
        cmd += ["-ss", str(inicio)]
    cmd += ["-i", str(caminho)]
    if dur:
        cmd += ["-t", str(dur)]
    cmd += ["-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg falhou: " + r.stderr.decode(errors="replace").strip().splitlines()[-1][:160])
    saida = r.stdout
    return np.frombuffer(saida, dtype=np.float32).copy()


@dataclass
class Config:
    modelo: str = "small"
    device: str = "cuda"
    compute: str = "float16"
    beam: int = 1
    batch: int = 8
    cpu_threads: int = 0
    diar_threads: int = 4
    limiar: float = 0.8
    diar_shift: float = 0.25  # window_shift_ratio da segmentação (o padrão do sherpa é 0,1)
    num_locutores: int = -1


@dataclass
class Transcritor:
    cfg: Config
    m: object = field(init=False)
    pipe: object = field(init=False, default=None)

    def __post_init__(self):
        from faster_whisper import BatchedInferencePipeline, WhisperModel

        c = self.cfg
        self.m = WhisperModel(c.modelo, device=c.device, compute_type=c.compute, download_root=str(HF_CACHE),
                              cpu_threads=c.cpu_threads if c.device == "cpu" else 0)
        self.pipe = BatchedInferencePipeline(self.m) if c.batch > 0 else None

    def palavras(self, audio: np.ndarray) -> list[dict]:
        c = self.cfg
        if self.pipe:
            segs, _ = self.pipe.transcribe(audio, beam_size=c.beam, batch_size=c.batch, language="en", word_timestamps=True)
        else:
            segs, _ = self.m.transcribe(audio, beam_size=c.beam, language="en", vad_filter=True, word_timestamps=True)
        return [{"w": w.word.strip(), "ini": w.start, "fim": w.end} for s in segs for w in (s.words or [])]


def atribuir(palavras: list[dict], diar: list[Segmento]) -> list[str]:
    """Locutor de cada palavra: maior sobreposição; sem sobreposição, o trecho mais próximo."""
    if not diar:
        return ["S?"] * len(palavras)
    ini = np.array([d[0] for d in diar])
    fim = np.array([d[1] for d in diar])
    nomes = sorted({d[2] for d in diar})
    col = np.array([nomes.index(d[2]) for d in diar])
    locs = []
    for p in palavras:
        ov = np.minimum(fim, p["fim"]) - np.maximum(ini, p["ini"])
        if ov.max() > 0:
            soma = np.bincount(col, weights=np.clip(ov, 0, None), minlength=len(nomes))
            locs.append(nomes[int(soma.argmax())])
        else:
            meio = (p["ini"] + p["fim"]) / 2
            locs.append(diar[int(np.abs((ini + fim) / 2 - meio).argmin())][2])
    return locs


def agrupar(palavras: list[dict], locs: list[str]) -> list[dict]:
    """Junta palavras consecutivas do mesmo locutor em segmentos {locutor, inicio, fim, texto}."""
    saida: list[dict] = []
    for p, loc in zip(palavras, locs):
        if saida and saida[-1]["locutor"] == loc:
            saida[-1]["fim"] = p["fim"]
            saida[-1]["texto"] += " " + p["w"]
        else:
            saida.append({"locutor": loc, "inicio": p["ini"], "fim": p["fim"], "texto": p["w"]})
    return saida


def juntar(palavras: list[dict], diar: list[Segmento]) -> list[dict]:
    """Atribui palavras a locutores e agrupa em segmentos."""
    return agrupar(palavras, atribuir(palavras, diar))


def acuracia_locutor_palavras(palavras: list[dict], diar_ref: list[Segmento], hip_por_palavra: list[str]) -> float:
    """Fração das palavras (cujo ponto médio cai em fala de referência) com o locutor certo, após mapeamento ótimo."""
    from scipy.optimize import linear_sum_assignment

    ini = np.array([s[0] for s in diar_ref])
    fim = np.array([s[1] for s in diar_ref])
    refl = [s[2] for s in diar_ref]
    pares = []
    for p, h in zip(palavras, hip_por_palavra):
        meio = (p["ini"] + p["fim"]) / 2
        k = np.where((ini <= meio) & (meio <= fim))[0]
        if len(k):
            pares.append((refl[int(k[0])], h))
    if not pares:
        return 0.0
    rs = sorted({r for r, _ in pares})
    hs = sorted({h for _, h in pares})
    m = np.zeros((len(rs), len(hs)))
    for r, h in pares:
        m[rs.index(r), hs.index(h)] += 1
    ri, hi = linear_sum_assignment(-m)
    return float(m[ri, hi].sum() / len(pares))


def processar(caminho: str, tr: Transcritor, sd, inicio: float = 0.0, dur: float | None = None) -> tuple[list[dict], dict, list[dict], list[Segmento]]:
    """Roda as quatro etapas em sequência e devolve (segmentos, tempos em segundos, palavras, diarização)."""
    import diar as dmod

    t = {}
    t0 = time.perf_counter()
    audio = extrair_audio(caminho, inicio, dur)
    t["extracao"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    pal = tr.palavras(audio)
    t["asr"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    dseg = dmod.diarizar(sd, audio) if sd is not None else []
    t["diarizacao"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    seg = juntar(pal, dseg)
    t["juncao"] = time.perf_counter() - t0
    t["audio_s"] = len(audio) / SR
    return seg, t, pal, dseg
