"""Arquivos ruins: (1) áudio degradado (8 kHz, ruído) sobre 3 conversas; (2) entradas quebradas ou sem fala.

(2) passa pelo Motor de filas para ver se o worker sobrevive e o que cada entrada produz.
"""
import json
import os
import subprocess
import time
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

import diar as dmod
import pipeline as pl
from asr_bench import carregar_ref
from comum import DADOS, MonitorGpu, SR, der, ler_rttm, normalizar
import jiwer

RUIM = DADOS / "ruins"
DEV = ["conv2_0", "conv3_0", "conv4_0"]


def com_ruido(x, snr_db, rng):
    p = float(np.mean(x**2))
    n = rng.normal(0, np.sqrt(p / 10 ** (snr_db / 10)), len(x)).astype(np.float32)
    return np.clip(x + n, -1, 1)


def degradacoes():
    rng = np.random.default_rng(0)
    return {
        "original": lambda x: x,
        "8 kHz": lambda x: resample_poly(resample_poly(x, 1, 2), 2, 1).astype(np.float32),
        "ruido SNR 10 dB": lambda x: com_ruido(x, 10, rng),
        "ruido SNR 0 dB": lambda x: com_ruido(x, 0, rng),
    }


def degradado():
    cfg = pl.Config(modelo="small", batch=8, beam=1)
    modelos = {"small": pl.Transcritor(cfg), "large-v3": pl.Transcritor(pl.Config(modelo="large-v3", batch=8, beam=1))}
    sd = dmod.criar(8, -1, 0.8, shift=0.25)
    audios = {n: sf.read(str(DADOS / f"{n}.wav"), dtype="float32")[0] for n in DEV}
    refs = {n: normalizar(carregar_ref(n)) for n in DEV}
    out = []
    for nome, f in degradacoes().items():
        reg = {"variante": nome}
        xs = {n: f(a) for n, a in audios.items()}
        for m, tr in modelos.items():
            hip = [normalizar(" ".join(p["w"] for p in tr.palavras(xs[n]))) or "<vazio>" for n in DEV]
            reg[f"wer_{m}"] = jiwer.wer([refs[n] for n in DEV], hip)
        tot = perd = fa = conf = 0.0
        est = []
        for n in DEV:
            ref = ler_rttm(DADOS / f"{n}.rttm")
            h = dmod.diarizar(sd, xs[n])
            d = der(ref, h)
            tot += d["total_s"]; perd += d["perdida"] * d["total_s"]; fa += d["falso_alarme"] * d["total_s"]; conf += d["confusao"] * d["total_s"]
            est.append((len({s[2] for s in ref}), len({s[2] for s in h})))
        reg.update({"der": (perd + fa + conf) / tot, "perdida": perd / tot, "falso_alarme": fa / tot, "confusao": conf / tot, "locutores_real_estimado": est})
        out.append(reg)
        print(reg, flush=True)
    return out


def criar_entradas():
    RUIM.mkdir(exist_ok=True)
    (RUIM / "vazio.wav").write_bytes(b"")
    (RUIM / "lixo.mp3").write_bytes(np.random.default_rng(1).bytes(200_000))
    mp4 = (DADOS / "video_leve.mp4").read_bytes()
    (RUIM / "mp4_truncado.mp4").write_bytes(mp4[: len(mp4) // 10])
    sf.write(RUIM / "silencio_60s.wav", np.zeros(60 * SR, dtype=np.float32), SR)
    sf.write(RUIM / "ruido_60s.wav", np.random.default_rng(2).normal(0, 0.1, 60 * SR).astype(np.float32), SR)
    sf.write(RUIM / "curto_0_5s.wav", sf.read(str(DADOS / "conv2_0.wav"), dtype="float32")[0][: SR // 2], SR)
    x = sf.read(str(DADOS / "conv2_0.wav"), dtype="float32")[0][: 60 * SR]
    sf.write(RUIM / "estereo_48k.wav", np.stack([x, x], 1).repeat(3, axis=0), 48000)
    sf.write(RUIM / "bom_60s.wav", x, SR)
    return sorted(p.name for p in RUIM.iterdir())


def entradas_quebradas():
    from fila import Motor

    nomes = criar_entradas()
    m = Motor(pl.Config(modelo="small", batch=8, beam=1), "completo", 1, aquecer=str(DADOS / "lote_00.wav"))
    m.iniciar()
    res = []
    for i, n in enumerate(nomes):
        t0 = time.time()
        m.enviar({"id": i, "caminho": str(RUIM / n)})
        r = m.resultado(timeout=600)
        res.append({"arquivo": n, "ok": r["ok"], "erro": r.get("erro"), "segundos": time.time() - t0, "audio_s": r.get("audio_s"), "palavras": r.get("palavras"), "locutores_segmentos": r.get("segmentos")})
        print(res[-1], flush=True)
    m.parar()
    return res


if __name__ == "__main__":
    out = {"load_average_inicio": list(os.getloadavg())}
    out["degradacao"] = degradado()
    out["entradas_quebradas"] = entradas_quebradas()
    out["load_average_fim"] = list(os.getloadavg())
    Path("parciais/robustez.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
