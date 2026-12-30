"""Mede a vazão (horas de áudio por hora de relógio) de uma configuração de workers.

Exemplo (sob a trava global):
  flock /tmp/claude-1000/mlsd-bench.lock python vazao.py --modo asr --n-asr 2 --modelo large-v3 \
     --compute int8_float16 --batch 8 --jobs lote --saida parciais/vazao.jsonl
Os modelos são carregados antes de a medição começar; o relógio roda do primeiro envio ao último resultado.
"""
from __future__ import annotations

import argparse
import json
import os
import queue
import time

from comum import DADOS, MonitorGpu, nvidia
from fila import Motor, MonitorRss
from pipeline import Config


def jobs_de(nome: str) -> list[dict]:
    if nome == "lote":  # 12 arquivos de ~5 min (~1 h)
        return [{"id": i, "caminho": str(DADOS / f"lote_{i:02d}.wav")} for i in range(12)]
    if nome.startswith("clips"):  # clipsN_D: N clipes de D segundos
        n, d = nome[5:].split("_")
        n, d = int(n), float(d)
        out, i = [], 0
        while len(out) < n:
            arq = DADOS / f"lote_{i % 12:02d}.wav"
            ini = (i // 12) * d
            out.append({"id": len(out), "caminho": str(arq), "inicio": ini, "dur": d})
            i += 1
        return out
    raise ValueError(nome)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modo", default="asr", choices=["asr", "completo", "separado", "diar"])
    ap.add_argument("--n-asr", type=int, default=1)
    ap.add_argument("--n-diar", type=int, default=0)
    ap.add_argument("--modelo", default="small")
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--compute", default="float16")
    ap.add_argument("--beam", type=int, default=1)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--cpu-threads", type=int, default=0)
    ap.add_argument("--diar-threads", type=int, default=4)
    ap.add_argument("--limiar", type=float, default=0.8)
    ap.add_argument("--diar-shift", type=float, default=0.25)
    ap.add_argument("--jobs", default="lote")
    ap.add_argument("--rotulo", default="")
    ap.add_argument("--saida", required=True)
    a = ap.parse_args()

    cfg = Config(modelo=a.modelo, device=a.device, compute=a.compute, beam=a.beam, batch=a.batch,
                 cpu_threads=a.cpu_threads, diar_threads=a.diar_threads, limiar=a.limiar, diar_shift=a.diar_shift)
    jobs = jobs_de(a.jobs)
    reg = {"rotulo": a.rotulo, "modo": a.modo, "n_asr": a.n_asr, "n_diar": a.n_diar, "config": vars(cfg), "jobs": a.jobs,
           "n_jobs": len(jobs), "load_average_inicio": list(os.getloadavg())}
    if a.device == "cuda":
        reg["vram_antes_mib"] = nvidia("memory.used")[0]  # o que já estava ocupado antes de subir os workers
    motor = Motor(cfg, a.modo, a.n_asr, a.n_diar, aquecer=str(DADOS / "lote_00.wav"))
    try:
        motor.iniciar()
        gpu = a.device == "cuda"
        mon = MonitorGpu(0.25) if gpu else None
        if mon:
            mon.__enter__()
            reg["vram_com_modelos_carregados_mib"] = mon.base_mib
        with MonitorRss(motor.pids()) as rss:
            t0 = time.time()
            for j in jobs:
                motor.enviar(j)
            res = []
            while len(res) < len(jobs):
                try:
                    res.append(motor.resultado(timeout=5))
                except queue.Empty:
                    mortos = [p.pid for p in motor.procs if not p.is_alive()]
                    if mortos:  # um worker morreu no meio (por exemplo, falta de VRAM): o job dele se perdeu
                        reg["workers_mortos"] = len(mortos)
                        break
                    if time.time() - t0 > 3600:
                        raise TimeoutError("sem resultado por 1 h")
            wall = time.time() - t0
        if mon:
            mon.__exit__()
            reg["gpu"] = mon.resumo()
        ok = [r for r in res if r["ok"]]
        audio = sum(r["audio_s"] for r in ok)
        reg["amostra_erros"] = sorted({r["erro"][:120] for r in res if not r["ok"]})[:3]
        reg.update({"ok": len(ok), "falhas": len(jobs) - len(ok), "audio_s": audio, "tempo_s": wall, "horas_audio_por_hora": audio / wall if wall else 0.0,
                    "rss_total_pico_mb": rss.pico, "rss_maior_worker_mb": rss.por_proc,
                    "tempo_medio_etapa_s": {k: sum(r["tempos"].get(k, 0) for r in ok) / max(len(ok), 1) for k in ("extracao", "asr", "diarizacao", "juncao")},
                    "latencia_job_s": sorted(r["t_fim"] - t0 for r in ok)})
    except Exception as e:
        reg["erro"] = f"{type(e).__name__}: {str(e)[:300]}"
    finally:
        motor.parar()
    reg["load_average_fim"] = list(os.getloadavg())
    with open(a.saida, "a") as f:
        f.write(json.dumps(reg, ensure_ascii=False) + "\n")
    print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in reg.items() if k not in ("latencia_job_s", "config")})


if __name__ == "__main__":
    main()
