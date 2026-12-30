"""Medições do artigo 2 de system design. Rode: python3 medir.py  (gera resultados.json; leva cerca de 2 minutos)"""
import concurrent.futures as cf, json, os, platform, random, shutil, sqlite3, tempfile, threading, time, timeit

import contencao as C
import tarefas as T
import tempo_real as R
import workflow as W

TMP = tempfile.mkdtemp(dir=os.path.expanduser("~"), prefix="sysdesign2_")


def us(fn, number, rounds=5):
    return min(timeit.timeit(fn, number=number) / number * 1e6 for _ in range(rounds))


def tarefas():
    out = {}
    st = T.JobStore()
    out["submit_us"] = us(lambda: st.submit({"v": 1}), 50_000)
    out["trabalho_sincrono_ms"] = 50.0
    # vazão com workers: job de E/S (10 ms) e job de CPU
    def run_threads(n_workers, n_jobs, handler):
        store = T.JobStore()
        for i in range(n_jobs):
            store.submit(i)
        t0 = time.perf_counter()
        def w():
            while T.worker_step(store, handler, now=time.time()):
                pass
        ts = [threading.Thread(target=w) for _ in range(n_workers)]
        [t.start() for t in ts]; [t.join() for t in ts]
        return n_jobs / (time.perf_counter() - t0)
    out["jobs_por_s_io_10ms"] = {str(w): run_threads(w, 200, lambda p: time.sleep(0.01)) for w in (1, 2, 4, 8, 16)}
    n = 64
    out["jobs_por_s_cpu"] = {}
    t0 = time.perf_counter(); [T.cpu_job(i) for i in range(n)]; serial = n / (time.perf_counter() - t0)
    out["jobs_por_s_cpu"]["serial"] = serial
    for w in (4, 8):
        with cf.ThreadPoolExecutor(w) as ex:
            t0 = time.perf_counter(); list(ex.map(T.cpu_job, range(n))); out["jobs_por_s_cpu"][f"{w}_threads"] = n / (time.perf_counter() - t0)
        with cf.ProcessPoolExecutor(w) as ex:
            list(ex.map(T.cpu_job, range(w)))   # aquece
            t0 = time.perf_counter(); list(ex.map(T.cpu_job, range(n))); out["jobs_por_s_cpu"][f"{w}_processos"] = n / (time.perf_counter() - t0)
    return out


def tempo_real():
    out = {}
    rnd = random.Random(11)
    gaps = [rnd.uniform(0.1, 0.3) for _ in range(40)]
    cases = {"polling_1s": ("poll", 1.0), "polling_100ms": ("poll", 0.1), "long_polling": ("longpoll", None), "sse": ("sse", None)}
    for label, (kind, interval) in cases.items():
        log = R.EventLog()
        srv, host = R.serve(log)
        res, stop = [], threading.Event()
        target = {"poll": lambda: R.client_poll(host, interval, 40, res, stop), "longpoll": lambda: R.client_longpoll(host, 40, res, stop), "sse": lambda: R.client_sse(host, 40, res, stop)}[kind]
        th = threading.Thread(target=target); th.start(); time.sleep(0.3)
        for i, g in enumerate(gaps):
            log.publish(i); time.sleep(g)
        th.join(timeout=3); stop.set(); srv.shutdown()
        lat = sorted(x * 1000 for x in res)
        out[label] = {"eventos_recebidos": len(lat), "media_ms": sum(lat) / len(lat), "p95_ms": lat[int(len(lat) * 0.95) - 1],
                      "requisicoes_http": log.requests[kind]}
    b = R.Broker()
    servers = [R.ChatServer(f"s{i}", b) for i in range(10)]
    for s in servers:
        for u in range(100):
            s.connect(f"u{u}")
    out["publicar_para_1000_clientes_em_10_servidores_us"] = us(lambda: servers[0].send("oi"), 300)
    return out


def contencao():
    out = {"estoque_20_8_threads_x_10_tentativas": {}}
    path = os.path.join(TMP, "t.db")
    for strat in ("naive", "pessimistic", "atomic", "optimistic"):
        C.open_db(path, 20)
        r = C.run_buyers(path, strat, 8, 10)
        out["estoque_20_8_threads_x_10_tentativas"][strat] = {"vendidos": r["sold"], "estoque_final": r["stock_left"], "tentativas_extras": r["retries"]}
    out["vazao_200_compras_estoque_grande"] = {}
    for threads in (2, 8, 32):
        row = {}
        for strat in ("pessimistic", "atomic", "optimistic"):
            C.open_db(path, 10_000)
            r = C.run_buyers(path, strat, threads, 200 // threads if threads != 32 else 6)
            row[strat] = {"compras_por_s": r["sold"] / r["seconds"], "retries_por_compra": r["retries"] / r["sold"]}
        out["vazao_200_compras_estoque_grande"][f"{threads}_threads"] = row
    return out


def workflow():
    steps = [(f"p{i}", lambda s, i=i: {**s, f"p{i}": True}) for i in range(5)]
    out = {}
    for label, path in (("memoria", ":memory:"), ("disco", os.path.join(TMP, "wf.db"))):
        db = sqlite3.connect(path)
        wf = W.DurableWorkflow(db, steps)
        n = {"i": 0}
        def one():
            n["i"] += 1
            wf.start(f"w{n['i']}", {})
            wf.run(f"w{n['i']}")
        out[f"fluxo_de_5_passos_{label}_us"] = us(one, 300 if label == "disco" else 3000, 3)
        db.close()
    def nada():
        s = {}
        for _n, fn in steps:
            s = fn(s) or s
    out["fluxo_de_5_passos_sem_persistir_us"] = us(nada, 100_000)
    return out


R_ = {"ambiente": {"python": platform.python_version(), "so": platform.platform(), "cpus": os.cpu_count()}}
for nome, fn in (("tarefas", tarefas), ("tempo_real", tempo_real), ("contencao", contencao), ("workflow", workflow)):
    R_[nome] = fn()
shutil.rmtree(TMP, ignore_errors=True)
json.dump(R_, open("resultados.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(R_, indent=1, ensure_ascii=False))
