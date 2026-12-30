"""Custo de extrair o áudio de arquivo de áudio e de vídeo (ffmpeg) e do VAD isolado (Silero)."""
import json
import os
import statistics
import subprocess
import time

import numpy as np

from comum import DADOS, SR, MonitorGpu
from pipeline import extrair_audio


def tempo(f, n=3):
    ts = []
    for _ in range(n):
        t0 = time.perf_counter()
        r = f()
        ts.append(time.perf_counter() - t0)
    return statistics.median(ts), r


def main():
    out = {"load_average_inicio": list(os.getloadavg())}
    itens = {}
    for nome, arq in [("wav_5min", "lote_00.wav"), ("mp4_leve_320x180", "video_leve.mp4"), ("mp4_720p30", "video_720p.mp4")]:
        p = DADOS / arq
        t, a = tempo(lambda: extrair_audio(str(p)))
        itens[nome] = {"tamanho_mb": p.stat().st_size / 1e6, "audio_s": len(a) / SR, "tempo_s": t, "vezes_tempo_real": len(a) / SR / t}
    p = DADOS / "video_720p.mp4"
    t, _ = tempo(lambda: subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(p), "-f", "null", "-"], check=True))
    itens["mp4_720p30_decodificando_o_video_tambem"] = {"tempo_s": t, "vezes_tempo_real": 300 / t}
    out["extracao"] = itens
    from faster_whisper.vad import VadOptions, get_speech_timestamps

    a = extrair_audio(str(DADOS / "lote_00.wav"))
    opts = VadOptions(max_speech_duration_s=30, min_silence_duration_ms=160)
    t, ts = tempo(lambda: get_speech_timestamps(a, opts))
    out["vad_silero_isolado"] = {"audio_s": len(a) / SR, "tempo_s": t, "vezes_tempo_real": len(a) / SR / t, "trechos": len(ts),
                                 "fala_s": sum(x["end"] - x["start"] for x in ts) / SR}
    out["load_average_fim"] = list(os.getloadavg())
    print(json.dumps(out, indent=1))
    with open("parciais/extracao.json", "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
