"""Refaz o que o desempenho.py mediu sob contaminação: tempo de treino (3 repetições, load registrado) e HTTP com 2 geradores de carga.
Uso: flock /tmp/claude-1000/mlsd-bench.lock python desempenho2.py   (gera desempenho2.json)"""
import json, os, statistics, subprocess, sys, time
import numpy as np
import psutil
import fraude as F
from desempenho import HERE, TS, MODEL_DIR


def treino(Xtr, ytr, nj, reps=3):
    ts, loads = [], []
    for _ in range(reps):
        loads.append(os.getloadavg()[0]); t0 = time.perf_counter(); F.make_xgb(n_jobs=nj).fit(Xtr, ytr); ts.append(time.perf_counter() - t0)
    return {"segundos": ts, "mediana_s": statistics.median(ts), "load1_antes": loads}


def http(model_path, thr, workers, geradores=2, conns=48, secs=8):
    port = 19100 + workers
    srv = subprocess.Popen([sys.executable, os.path.join(HERE, "servir.py"), str(port), str(workers), model_path, str(thr)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(3.0)
        load0 = os.getloadavg()[0]
        ps = [subprocess.Popen(["node", "--experimental-strip-types", "--no-warnings", os.path.join(TS, "carga.ts"), f"http://127.0.0.1:{port}/score", str(conns), str(secs)], stdout=subprocess.PIPE, text=True) for _ in range(geradores)]
        rs = [json.loads(p.communicate(timeout=secs + 60)[0].strip().splitlines()[-1]) for p in ps]
        kids = psutil.Process(srv.pid).children(recursive=True)
        return {"geradores": geradores, "conexoes_total": conns * geradores, "load1_antes": load0, "rps_total": sum(r["rps"] for r in rs), "erros": sum(r["erros"] for r in rs),
                "p50_ms": statistics.mean(r["p50_ms"] for r in rs), "p95_ms": statistics.mean(r["p95_ms"] for r in rs), "p99_ms": max(r["p99_ms"] for r in rs),
                "rss_mb_por_worker": float(np.mean([c.memory_info().rss for c in kids]) / 1e6) if kids else None}
    finally:
        srv.terminate(); srv.wait(); subprocess.run(["pkill", "-f", f"servir.py {port}"], check=False)


if __name__ == "__main__":
    out = {"load_inicial": os.getloadavg()}
    df = F.load(); tr, _, _ = F.time_split(df); Xtr, ytr = F.Xy(tr)
    etapa = sys.argv[1] if len(sys.argv) > 1 else "tudo"
    if etapa in ("treino", "tudo"):
        out["treino_xgboost_300_arvores_199364_linhas"] = {f"{nj}_threads": treino(Xtr, ytr, nj) for nj in (1, 2, 4, 8, 16)}
        json.dump(out, open("desempenho2_treino.json", "w"), indent=1, ensure_ascii=False)
    xpath = os.path.join(MODEL_DIR, "fraude_xgb.json")
    if etapa in ("http", "tudo"):
        out["http"] = {}
        for w in (1, 2, 4, 6, 8):
            out["http"][str(w)] = http(xpath, 0.03, w)
            json.dump(out, open("desempenho2_http.json", "w"), indent=1, ensure_ascii=False)
    out["load_final"] = os.getloadavg(); print("fim", etapa)
