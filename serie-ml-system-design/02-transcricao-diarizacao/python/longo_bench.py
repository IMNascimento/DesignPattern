"""Arquivo longo (todo o test-clean concatenado, ~6 h): ASR inteiro ou diarização de uma fatia.

  python longo_bench.py asr --modelo large-v3 --compute float16 --batch 8 --saida parciais/longo.jsonl
  python longo_bench.py diar --min 30 --saida parciais/longo.jsonl
"""
import argparse
import json
import os
import resource
import time

import jiwer

import diar as dmod
import pipeline as pl
from comum import DADOS, MonitorGpu, SR, der, ler_rttm, normalizar


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("modo", choices=["asr", "diar"])
    ap.add_argument("--modelo", default="large-v3")
    ap.add_argument("--compute", default="float16")
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--beam", type=int, default=1)
    ap.add_argument("--min", type=float, default=30)
    ap.add_argument("--limiar", type=float, default=0.8)
    ap.add_argument("--shift", type=float, default=0.1)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--saida", required=True)
    a = ap.parse_args()
    reg = {"modo": a.modo, "load_average_inicio": list(os.getloadavg())}
    j = json.loads((DADOS / "longo.json").read_text())["segmentos"]
    t0 = time.perf_counter()
    if a.modo == "asr":
        audio = pl.extrair_audio(str(DADOS / "longo.wav"))
        reg["extracao_s"] = time.perf_counter() - t0
        tr = pl.Transcritor(pl.Config(modelo=a.modelo, compute=a.compute, batch=a.batch, beam=a.beam))
        tr.palavras(audio[: 20 * SR])
        with MonitorGpu(0.5) as mon:
            t0 = time.perf_counter()
            pal = tr.palavras(audio)
            wall = time.perf_counter() - t0
        hip = normalizar(" ".join(p["w"] for p in pal))
        ref = normalizar(" ".join(s["texto"] for s in j))
        reg.update({"config": {"modelo": a.modelo, "compute": a.compute, "batch": a.batch, "beam": a.beam}, "audio_s": len(audio) / SR,
                    "tempo_s": wall, "rtf_x": len(audio) / SR / wall, "palavras_ref": len(ref.split()), "palavras_hip": len(hip.split()),
                    "wer": jiwer.wer(ref, hip), "gpu": mon.resumo()})
    else:
        fim = a.min * 60
        audio = pl.extrair_audio(str(DADOS / "longo.wav"), 0, fim)
        ref = [(s[0], min(s[1], len(audio) / SR), s[2]) for s in ler_rttm(DADOS / "longo.rttm") if s[0] < len(audio) / SR]
        sd = dmod.criar(a.threads, -1, a.limiar, shift=a.shift)
        t0 = time.perf_counter()
        hip = dmod.diarizar(sd, audio)
        wall = time.perf_counter() - t0
        d = der(ref, hip)
        reg.update({"min": a.min, "threads": a.threads, "shift": a.shift, "audio_s": len(audio) / SR, "tempo_s": wall, "rtf_x": len(audio) / SR / wall,
                    "locutores_reais": len({s[2] for s in ref}), "locutores_estimados": len({s[2] for s in hip}), **{k: d[k] for k in ("der", "perdida", "falso_alarme", "confusao")}})
    reg["pico_rss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    reg["load_average_fim"] = list(os.getloadavg())
    with open(a.saida, "a") as f:
        f.write(json.dumps(reg) + "\n")
    print(reg)


if __name__ == "__main__":
    main()
