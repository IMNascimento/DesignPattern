"""Pipeline completo (extração, ASR com palavras, diarização, junção) em sequência, um processo.

Mede RTF fim a fim, distribuição do tempo, WER, DER da diarização e acerto de locutor por palavra.
"""
from __future__ import annotations

import argparse
import json
import os
import resource
import time

import jiwer

import diar as dmod
import pipeline as pl
from asr_bench import CONJUNTOS, carregar_ref
from comum import DADOS, HF_CACHE, MonitorGpu, SR, der, ler_rttm, normalizar


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo", default="large-v3")
    ap.add_argument("--compute", default="float16")
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--beam", type=int, default=1)
    ap.add_argument("--limiar", type=float, default=0.8)
    ap.add_argument("--diar-shift", type=float, default=0.25)
    ap.add_argument("--diar-threads", type=int, default=8)
    ap.add_argument("--alvo", default="eval", help="eval (12 conversas .wav) ou video_leve / video_720p")
    ap.add_argument("--saida", required=True)
    a = ap.parse_args()

    cfg = pl.Config(modelo=a.modelo, compute=a.compute, batch=a.batch, beam=a.beam, diar_threads=a.diar_threads, limiar=a.limiar, diar_shift=a.diar_shift)
    tr = pl.Transcritor(cfg)
    sd = dmod.criar(a.diar_threads, -1, a.limiar, shift=a.diar_shift)
    reg = {"config": vars(cfg), "alvo": a.alvo, "load_average_inicio": list(os.getloadavg())}
    if a.alvo in ("eval", "fumaca"):  # fumaca: 1 conversa, só para testar o script
        alvos = [(n, str(DADOS / f"{n}.wav")) for n in (CONJUNTOS["eval"] if a.alvo == "eval" else ["conv3_0"])]
    else:
        alvos = [(a.alvo, str(DADOS / f"{a.alvo}.mp4"))]
    warm = pl.extrair_audio(alvos[0][1], 0, 20)
    tr.palavras(warm)
    dmod.diarizar(sd, warm)
    tot = {"extracao": 0.0, "asr": 0.0, "diarizacao": 0.0, "juncao": 0.0}
    dur = 0.0
    refs, hips, acertos = [], [], []
    exemplo = None
    with MonitorGpu(0.25) as mon:
        t0 = time.perf_counter()
        for nome, caminho in alvos:
            seg, t, pal, dseg = pl.processar(caminho, tr, sd)
            for k in tot:
                tot[k] += t[k]
            dur += t["audio_s"]
            if a.alvo in ("eval", "fumaca"):
                pal_txt = " ".join(s["texto"] for s in seg)
                refs.append(normalizar(carregar_ref(nome)))
                hips.append(normalizar(pal_txt) or "<vazio>")
                ref_rttm = ler_rttm(DADOS / f"{nome}.rttm")
                locs = pl.atribuir(pal, dseg)
                acertos.append((pl.acuracia_locutor_palavras(pal, ref_rttm, locs), len(pal)))
                if nome == "conv3_0":
                    exemplo = seg[:6]
        wall_total = time.perf_counter() - t0
    soma_etapas = sum(tot.values())
    reg.update({"audio_s": dur, "tempo_etapas_s": tot, "soma_etapas_s": soma_etapas, "rtf_fim_a_fim_x": dur / soma_etapas,
                "fracao_do_tempo": {k: v / soma_etapas for k, v in tot.items()}, "gpu": mon.resumo(),
                "pico_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024})
    if a.alvo in ("eval", "fumaca"):
        reg["wer"] = jiwer.wer(refs, hips)
        reg["acuracia_locutor_por_palavra"] = sum(x * n for x, n in acertos) / sum(n for _, n in acertos)
        reg["exemplo_saida"] = exemplo
    reg["load_average_fim"] = list(os.getloadavg())
    with open(a.saida, "a") as f:
        f.write(json.dumps(reg, ensure_ascii=False) + "\n")
    print(json.dumps({k: v for k, v in reg.items() if k != "exemplo_saida"}, ensure_ascii=False)[:900])


if __name__ == "__main__":
    main()
