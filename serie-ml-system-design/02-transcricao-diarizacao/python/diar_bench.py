"""Mede diarização: DER, locutores estimados e RTF em CPU. Uma linha JSON por execução.

Uso: flock /tmp/claude-1000/mlsd-bench.lock python diar_bench.py --threads 4 --limiar 0.7 \
        --conjunto eval --saida parciais/diar.jsonl [--oraculo 1] [--int8 1]
"""
from __future__ import annotations

import argparse
import json
import os
import resource
import time

import soundfile as sf

import diar
from asr_bench import CONJUNTOS
from comum import DADOS, SR, der, ler_rttm

CONJUNTOS_D = dict(CONJUNTOS)
CONJUNTOS_D["dev"] = ["conv2_0", "conv3_0", "conv4_0"]
CONJUNTOS_D["teste"] = [f"conv{n}_{i}" for n in (2, 3, 4) for i in (1, 2, 3)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--limiar", type=float, default=0.5)
    ap.add_argument("--oraculo", type=int, default=0, help="1: usa o número real de locutores")
    ap.add_argument("--int8", type=int, default=0)
    ap.add_argument("--shift", type=float, default=0.1, help="window_shift_ratio da segmentação (0,1 padrão)")
    ap.add_argument("--conjunto", default="eval")
    ap.add_argument("--saida", required=True)
    a = ap.parse_args()
    nomes = CONJUNTOS_D[a.conjunto]
    linhas = []
    tot = {"s": 0.0, "perd": 0.0, "fa": 0.0, "conf": 0.0, "perd25": 0.0, "fa25": 0.0, "conf25": 0.0, "t25": 0.0}
    dur = tempo = 0.0
    la = list(os.getloadavg())
    for i, n in enumerate(nomes):
        x = sf.read(str(DADOS / f"{n}.wav"), dtype="float32")[0]
        ref = ler_rttm(DADOS / f"{n}.rttm")
        real = len({s[2] for s in ref})
        sd = diar.criar(a.threads, num_clusters=real if a.oraculo else -1, limiar=a.limiar, int8=bool(a.int8), shift=a.shift)
        if i == 0:
            sd.process(x[: 20 * SR])  # aquecimento
        t0 = time.perf_counter()
        hip = diar.diarizar(sd, x)
        dt = time.perf_counter() - t0
        d0 = der(ref, hip)
        d25 = der(ref, hip, colar=0.25)
        est = len({s[2] for s in hip})
        linhas.append({"arquivo": n, "locutores_reais": real, "locutores_estimados": est, "der": d0["der"], "der_colar": d25["der"], "tempo_s": dt, "audio_s": len(x) / SR})
        tot["s"] += d0["total_s"]
        tot["perd"] += d0["perdida"] * d0["total_s"]
        tot["fa"] += d0["falso_alarme"] * d0["total_s"]
        tot["conf"] += d0["confusao"] * d0["total_s"]
        tot["t25"] += d25["total_s"]
        tot["perd25"] += d25["perdida"] * d25["total_s"]
        tot["fa25"] += d25["falso_alarme"] * d25["total_s"]
        tot["conf25"] += d25["confusao"] * d25["total_s"]
        dur += len(x) / SR
        tempo += dt
    reg = {
        "threads": a.threads, "shift": a.shift, "limiar": a.limiar, "oraculo": a.oraculo, "int8": a.int8, "conjunto": a.conjunto,
        "audio_s": dur, "tempo_s": tempo, "rtf_x": dur / tempo,
        "der": (tot["perd"] + tot["fa"] + tot["conf"]) / tot["s"], "perdida": tot["perd"] / tot["s"], "falso_alarme": tot["fa"] / tot["s"], "confusao": tot["conf"] / tot["s"],
        "der_colar_025": (tot["perd25"] + tot["fa25"] + tot["conf25"]) / tot["t25"],
        "acerto_n_locutores": sum(l["locutores_reais"] == l["locutores_estimados"] for l in linhas) / len(linhas),
        "erro_medio_abs_n_locutores": sum(abs(l["locutores_reais"] - l["locutores_estimados"]) for l in linhas) / len(linhas),
        "arquivos": linhas, "pico_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
        "load_average_inicio": la, "load_average_fim": list(os.getloadavg()),
    }
    with open(a.saida, "a") as f:
        f.write(json.dumps(reg) + "\n")
    print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in reg.items() if k != "arquivos"})


if __name__ == "__main__":
    main()
