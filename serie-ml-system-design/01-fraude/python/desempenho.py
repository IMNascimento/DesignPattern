"""Medições de desempenho do artigo 1 (tempo, memória, escala). Rode com a máquina parada: python desempenho.py (gera desempenho.json)."""
import json, multiprocessing as mp, os, platform, subprocess, sys, time
import numpy as np
import psutil

import fraude as F

MODEL_DIR = os.path.expanduser("~/.cache/mlsd")
HERE = os.path.dirname(os.path.abspath(__file__))
TS = os.path.join(os.path.dirname(HERE), "typescript")


def med(fn, n=2000):
    ts = []
    for _ in range(n):
        t0 = time.perf_counter(); fn(); ts.append(time.perf_counter() - t0)
    ts.sort()
    return {"mediana_us": ts[len(ts) // 2] * 1e6, "p99_us": ts[int(len(ts) * 0.99)] * 1e6}


def _score_loop(model_path, batch, seconds, q):
    import xgboost as xgb
    b = xgb.Booster(model_file=model_path); b.set_param({"nthread": 1})
    X = np.random.default_rng(0).normal(size=(batch, 29)).astype(np.float32)
    n, end = 0, time.perf_counter() + seconds
    while time.perf_counter() < end:
        b.inplace_predict(X); n += batch
    q.put(n / seconds)


def escala_de_processos(model_path, batch):
    out = {}
    for p in (1, 2, 4, 8, 12, 16):
        ctx = mp.get_context("spawn")        # fork depois de usar OpenMP (XGBoost) pode travar
        q = ctx.Queue()
        ps = [ctx.Process(target=_score_loop, args=(model_path, batch, 3.0, q)) for _ in range(p)]
        [x.start() for x in ps]; [x.join() for x in ps]
        out[str(p)] = sum(q.get() for _ in ps)
    return out


def http(model_path, thr, workers, conns=64, secs=8):
    port = 18900 + workers
    srv = subprocess.Popen([sys.executable, os.path.join(HERE, "servir.py"), str(port), str(workers), model_path, str(thr)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(3.0)
        r = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", os.path.join(TS, "carga.ts"), f"http://127.0.0.1:{port}/score", str(conns), str(secs)], capture_output=True, text=True, timeout=secs + 60)
        res = json.loads(r.stdout.strip().splitlines()[-1])
        kids = [c for c in psutil.Process(srv.pid).children(recursive=True)]
        res["rss_mb_por_worker"] = float(np.mean([c.memory_info().rss for c in kids]) / 1e6) if kids else None
        return res
    finally:
        srv.terminate(); srv.wait()
        subprocess.run(["pkill", "-f", f"servir.py {port}"], check=False)


if __name__ == "__main__":
    out = {"ambiente": {"python": platform.python_version(), "cpus": os.cpu_count(), "carga_inicial": os.getloadavg()}}
    df = F.load(); tr, va, te = F.time_split(df)
    Xtr, ytr = F.Xy(tr); Xte, yte = F.Xy(te)
    import xgboost as xgb, lightgbm as lgb
    xm = F.make_xgb(n_jobs=4).fit(Xtr, ytr); lm = F.make_lgbm(n_jobs=4).fit(Xtr, ytr); lr = F.make_lr().fit(Xtr, ytr)
    os.makedirs(MODEL_DIR, exist_ok=True)
    xpath, lpath = os.path.join(MODEL_DIR, "fraude_xgb.json"), os.path.join(MODEL_DIR, "fraude_lgbm.txt")
    xm.get_booster().save_model(xpath); lm.booster_.save_model(lpath)
    xb = xgb.Booster(model_file=xpath); xb.set_param({"nthread": 1}); lb = lgb.Booster(model_file=lpath)
    X1 = Xte[:1].astype(np.float32); X1d = Xte[:1]
    out["modelos"] = {"xgboost_json_kb": os.path.getsize(xpath) / 1024, "lightgbm_txt_kb": os.path.getsize(lpath) / 1024, "arvores": 300}
    out["uma_transacao"] = {
        "xgboost_inplace_predict": med(lambda: xb.inplace_predict(X1)),
        "xgboost_sklearn_predict_proba": med(lambda: xm.predict_proba(X1d)),
        "lightgbm_booster_predict": med(lambda: lb.predict(X1d, num_threads=1)),
        "lightgbm_sklearn_predict_proba": med(lambda: lm.predict_proba(X1d)),
        "regressao_logistica_predict_proba": med(lambda: lr.predict_proba(X1d)),
    }
    out["lote_xgboost_1_thread_linhas_por_s"] = {}
    for b in (1, 10, 100, 1000, 10000):
        Xb = np.tile(Xte[:1], (b, 1)).astype(np.float32)
        t = med(lambda: xb.inplace_predict(Xb), n=max(30, 3000 // b))
        out["lote_xgboost_1_thread_linhas_por_s"][str(b)] = b / (t["mediana_us"] / 1e6)
    out["escala_de_processos_linhas_por_s"] = {"lote_1": escala_de_processos(xpath, 1), "lote_100": escala_de_processos(xpath, 100)}
    out["treino_s"] = {}
    for nj in (1, 4, 16):
        t0 = time.perf_counter(); F.make_xgb(n_jobs=nj).fit(Xtr, ytr); out["treino_s"][f"{nj}_threads"] = time.perf_counter() - t0
    for rep in (4, 10):
        Xr, yr = np.tile(Xtr, (rep, 1)), np.tile(ytr, rep)
        t0 = time.perf_counter(); F.make_xgb(n_jobs=16).fit(Xr, yr); out["treino_s"][f"16_threads_dados_x{rep}_repetidos"] = time.perf_counter() - t0
    thr = 0.03
    out["http_http_server_minimo"] = {str(w): http(xpath, thr, w) for w in (1, 2, 4, 8)}
    out["ambiente"]["carga_final"] = os.getloadavg()
    json.dump(out, open("desempenho.json", "w"), indent=1, ensure_ascii=False)
    print(json.dumps(out, indent=1, ensure_ascii=False))
