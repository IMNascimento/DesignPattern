"""Mede UMA configuração de transcrição (um processo por configuração) e escreve uma linha JSON.

Uso (sob a trava global):
  flock /tmp/claude-1000/mlsd-bench.lock python asr_bench.py --modelo small --device cuda \
      --compute float16 --beam 5 --batch 8 --conjunto eval --saida parciais/asr.jsonl
batch=0: WhisperModel.transcribe sequencial; batch>0: BatchedInferencePipeline (VAD sempre ligado).
"""
from __future__ import annotations

import argparse
import json
import os
import resource
import time
from pathlib import Path

import numpy as np
import soundfile as sf

from comum import DADOS, HF_CACHE, MonitorGpu, SR, nvidia, wer
import jiwer
from comum import normalizar

CONJUNTOS = {
    "eval": [f"conv{n}_{i}" for n in (2, 3, 4) for i in range(4)],  # 12 conversas, ~31 min
    "cpu": ["conv2_0", "conv3_0", "conv4_0"],  # ~7,6 min
    "cpu_pesado": ["conv3_0"],  # ~2,5 min (medium e large-v3 em CPU)
}


def carregar_ref(nome: str) -> str:
    j = json.loads((DADOS / f"{nome}.json").read_text())
    return " ".join(s["texto"] for s in j["segmentos"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo", required=True)
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--compute", default="float16")
    ap.add_argument("--beam", type=int, default=5)
    ap.add_argument("--batch", type=int, default=0)
    ap.add_argument("--vad", type=int, default=0)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--conjunto", default="eval")
    ap.add_argument("--saida", required=True)
    a = ap.parse_args()

    from faster_whisper import BatchedInferencePipeline, WhisperModel

    nomes = CONJUNTOS[a.conjunto]
    audios = [sf.read(str(DADOS / f"{n}.wav"), dtype="float32")[0] for n in nomes]
    refs = [carregar_ref(n) for n in nomes]
    dur = sum(len(x) for x in audios) / SR
    reg = {k: v for k, v in vars(a).items() if k != "saida"}
    reg["load_average_inicio"] = list(os.getloadavg())
    reg["audio_s"] = dur
    gpu = a.device == "cuda"
    try:
        t0 = time.perf_counter()
        m = WhisperModel(a.modelo, device=a.device, compute_type=a.compute, download_root=str(HF_CACHE),
                         cpu_threads=a.threads if not gpu else 0)
        reg["carga_modelo_s"] = time.perf_counter() - t0
        pipe = BatchedInferencePipeline(m) if a.batch > 0 else None

        def run(x):
            if pipe:
                segs, _ = pipe.transcribe(x, beam_size=a.beam, batch_size=a.batch, language="en")
            else:
                segs, _ = m.transcribe(x, beam_size=a.beam, language="en", vad_filter=bool(a.vad))
            return " ".join(s.text for s in segs)

        run(audios[0][: 20 * SR])  # aquecimento (alocações, autotune)
        mon = MonitorGpu(0.2) if gpu else None
        if mon:
            mon.__enter__()
        t0 = time.perf_counter()
        hips = [run(x) for x in audios]
        wall = time.perf_counter() - t0
        if mon:
            mon.__exit__()
            reg["gpu"] = mon.resumo()
        r = [normalizar(x) for x in refs]
        h = [normalizar(x) or "<vazio>" for x in hips]
        out = jiwer.process_words(r, h)
        nref = sum(len(x.split()) for x in r)
        reg.update({
            "tempo_s": wall, "rtf_x": dur / wall, "wer": out.wer,
            "palavras_ref": nref, "substituicoes": out.substitutions, "delecoes": out.deletions, "insercoes": out.insertions,
            "pico_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
            "load_average_fim": list(os.getloadavg()),
        })
    except Exception as e:  # OOM etc. também é resultado
        reg["erro"] = f"{type(e).__name__}: {str(e)[:200]}"
    with open(a.saida, "a") as f:
        f.write(json.dumps(reg, ensure_ascii=False) + "\n")
    print(json.dumps(reg, ensure_ascii=False)[:400])


if __name__ == "__main__":
    main()
