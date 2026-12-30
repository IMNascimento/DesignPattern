"""Medições do artigo de carga e concorrência. Rode: python3 medir.py  (gera resultados.json; leva alguns minutos)

Confira `uptime` antes: com a máquina ocupada os números de tempo real e de threads variam. O load average de cada seção
fica registrado em resultados.json. Tempo virtual (limitadores, balanceamento, breaker, retry) é determinístico.
"""
import concurrent.futures as cf, json, os, platform, random, shutil, sqlite3, statistics, tempfile, threading, time, timeit, tracemalloc

import balanceamento as B
import contencao as C
import idempotencia as I
import limitadores as L
import resiliencia as RS
import sobrecarga as SO
import tarefas as T
import tempo_real as R
import workflow as W

TMP = tempfile.mkdtemp(dir=os.path.expanduser("~"), prefix="sysdesign2b_")
LOAD = {}


def us(fn, number, rounds=5):
    return min(timeit.timeit(fn, number=number) / number * 1e6 for _ in range(rounds))


def med(results):
    """Mediana recursiva de uma lista de resultados com a mesma forma (dicts, listas e números)."""
    first = results[0]
    if isinstance(first, dict):
        return {k: med([r[k] for r in results]) for k in first}
    if isinstance(first, list):
        return [med([r[i] for r in results]) for i in range(len(first))]
    if isinstance(first, (int, float)) and not isinstance(first, bool):
        return statistics.median(results)
    return first


def repeat(n, fn):
    return med([fn() for _ in range(n)])


def esperar_load(limite=3.0, max_s=240):
    """Espera o load average de 1 minuto cair abaixo de `limite` (a máquina é compartilhada); desiste depois de `max_s`."""
    t0 = time.time()
    while os.getloadavg()[0] > limite and time.time() - t0 < max_s:
        time.sleep(5)


def secao(nome, fn):
    esperar_load()
    LOAD[nome] = {"antes": os.getloadavg()}
    t0 = time.time()
    r = fn()
    LOAD[nome]["depois"] = os.getloadavg()
    LOAD[nome]["segundos"] = round(time.time() - t0, 1)
    print("seção", nome, LOAD[nome], flush=True)
    return r


# ---- 1. rate limiting -----------------------------------------------------------------------------------------------------------------
def rate_limit():
    out = {}
    algos = {"janela_fixa": lambda: L.FixedWindow(100, 1.0), "janela_deslizante_registro": lambda: L.SlidingWindowLog(100, 1.0),
             "janela_deslizante_contador": lambda: L.SlidingWindowCounter(100, 1.0),
             "balde_capacidade_100": lambda: L.TokenBucket(100, 100), "balde_capacidade_10": lambda: L.TokenBucket(100, 10)}
    # cliente que espera até 0,9 s e dispara 1 pedido por ms até 1,1 s (200 pedidos atravessando a virada da janela)
    burst = [0.9 + i / 1000 for i in range(200)]
    out["borda_200_pedidos_em_0_2s_limite_100_por_s"] = {}
    for k, mk in algos.items():
        lim = mk()
        ok = [t for t in burst if lim.allow(t)]
        out["borda_200_pedidos_em_0_2s_limite_100_por_s"][k] = {"aceitos": len(ok), "maximo_em_qualquer_1s": L.max_in_any_window(ok, 1.0)}
    # cliente insistente: 1 pedido por ms durante 5 s
    steady = [i / 1000 for i in range(5000)]
    out["insistente_1_por_ms_durante_5s"] = {}
    for k, mk in algos.items():
        lim = mk()
        ok = [t for t in steady if lim.allow(t)]
        out["insistente_1_por_ms_durante_5s"][k] = {"aceitos": len(ok), "maximo_em_qualquer_1s": L.max_in_any_window(ok, 1.0)}
    # custo por chamada (um núcleo, uma chave)
    def per_call(mk, step):
        lim, t = mk(), [0.0]
        def f():
            t[0] += step
            lim.allow(t[0])
        return us(f, 100_000, 5)
    out["tempo_por_chamada_us"] = {"ritmo_50_por_s_todas_aceitas": {k: per_call(mk, 0.02) for k, mk in algos.items()},
                                   "ritmo_1000_por_s_maioria_recusada": {k: per_call(mk, 0.001) for k, mk in algos.items()}}
    # memória por chave: 10.000 clientes, cada um com 100 pedidos aceitos na janela
    out["memoria_por_chave_bytes"] = {}
    for k, mk in algos.items():
        tracemalloc.start()
        base = tracemalloc.get_traced_memory()[0]
        limiters = []
        for _ in range(10_000):
            lim = mk()
            for i in range(100):
                lim.allow(0.5 + i / 1000)
            limiters.append(lim)
        out["memoria_por_chave_bytes"][k] = (tracemalloc.get_traced_memory()[0] - base) / 10_000
        tracemalloc.stop()
        del limiters
    # com threads e relógio real: 8 threads martelando por 2 s, limite 100 por segundo
    def real(mk):
        lim, stop = mk(), threading.Event()
        allowed, lk, t0 = [], threading.Lock(), time.monotonic()
        def hammer():
            mine = []
            while not stop.is_set():
                now = time.monotonic() - t0
                if lim.allow(now):
                    mine.append(now)
                time.sleep(0.0005)
            with lk:
                allowed.extend(mine)
        ts = [threading.Thread(target=hammer) for _ in range(8)]
        [t.start() for t in ts]
        time.sleep(2.0)
        stop.set(); [t.join() for t in ts]
        allowed.sort()
        return {"aceitos_em_2s": len(allowed), "maximo_em_qualquer_1s": L.max_in_any_window(allowed, 1.0)}
    out["threads_reais_8x_2s_limite_100_por_s"] = {k: repeat(3, lambda mk=mk: real(mk)) for k, mk in algos.items()}
    return out


# ---- 2. balanceamento -------------------------------------------------------------------------------------------------------------------
def balanceamento():
    pols = ("round_robin", "hash", "least_connections", "two_choices")
    cenarios = {
        "homogeneo_4x10ms_240_por_s": ([0.01] * 4, 240, False),
        "heterogeneo_3x10ms_1x40ms_80_por_s": ([0.01, 0.01, 0.01, 0.04], 80, False),
        "heterogeneo_3x10ms_1x40ms_240_por_s": ([0.01, 0.01, 0.01, 0.04], 240, False),
        "homogeneo_chave_quente_300_por_s": ([0.01] * 4, 300, True),
    }
    out = {"modelo": "simulação com tempo virtual, 10 s por execução, mediana de 5 sementes; tempo de serviço exponencial"}
    for nome, (srv, rate, hot) in cenarios.items():
        out[nome] = {p: med([B.simulate(p, srv, rate, 10, seed, hot_keys=hot) for seed in range(1, 6)]) for p in pols}
    return out


# ---- 3. timeouts, retry, circuit breaker ------------------------------------------------------------------------------------------------
def resiliencia():
    out = {"queda_de_30s_em_60s_20_req_por_s": {m: RS.simulate_outage(m) for m in ("nada", "retry", "breaker")}}
    out["breaker_por_tempo_de_abertura"] = {f"{r}s": RS.simulate_outage("breaker", reset_s=r) for r in (1, 5, 7, 12, 20)}
    out["camadas_de_retry_chamadas_ao_servico_morto"] = {f"{n}_camadas_x_3": RS.layered_calls(n, 3) for n in (1, 2, 3)}
    out["tempestade_de_retries_500_clientes"] = {s: med([RS.retry_storm(s, seed=sd) for sd in range(1, 6)]) for s in ("fixo", "recuo")}
    def bare():
        return "ok"
    br = RS.CircuitBreaker()
    out["custo_do_breaker_fechado_us"] = {"sem_breaker": us(bare, 200_000), "com_breaker": us(lambda: br.call(bare, 0.0), 200_000)}
    srv, host = RS.serve_slow(0.5)
    def timeout_run(to):
        t0 = time.perf_counter()
        with cf.ThreadPoolExecutor(8) as ex:
            r = list(ex.map(lambda _: RS.call_with_timeout(host, to), range(40)))
        return {"segundos_para_40_chamadas_em_8_threads": time.perf_counter() - t0, "chamadas_que_deram_certo": sum(r)}
    out["timeout_http_servidor_com_0_5s_de_atraso"] = {"timeout_50ms": repeat(3, lambda: timeout_run(0.05)),
                                                       "timeout_5s": repeat(3, lambda: timeout_run(5.0))}
    srv.shutdown()
    return out


# ---- 4. tarefas longas ---------------------------------------------------------------------------------------------------------------------
def tarefas():
    out = {}
    st = T.JobStore()
    out["submit_us"] = us(lambda: st.submit({"v": 1}), 50_000)
    out["trabalho_sincrono_ms"] = 50.0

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
    out["jobs_por_s_io_10ms"] = {str(w): statistics.median(run_threads(w, 200, lambda p: time.sleep(0.01)) for _ in range(3)) for w in (1, 2, 4, 8, 16)}
    n = 64

    def cpu_round():
        o = {}
        t0 = time.perf_counter(); [T.cpu_job(i) for i in range(n)]; o["serial"] = n / (time.perf_counter() - t0)
        for w in (4, 8):
            with cf.ThreadPoolExecutor(w) as ex:
                t0 = time.perf_counter(); list(ex.map(T.cpu_job, range(n))); o[f"{w}_threads"] = n / (time.perf_counter() - t0)
            with cf.ProcessPoolExecutor(w) as ex:
                list(ex.map(T.cpu_job, range(w)))
                t0 = time.perf_counter(); list(ex.map(T.cpu_job, range(n))); o[f"{w}_processos"] = n / (time.perf_counter() - t0)
        return o
    out["jobs_por_s_cpu"] = repeat(3, cpu_round)
    return out


# ---- 5. tempo real -----------------------------------------------------------------------------------------------------------------------------
def tempo_real():
    def one():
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
            out[label] = {"eventos_recebidos": len(lat), "media_ms": sum(lat) / len(lat), "p95_ms": lat[int(len(lat) * 0.95) - 1], "requisicoes_http": log.requests[kind]}
        return out
    out = repeat(3, one)
    b = R.Broker()
    servers = [R.ChatServer(f"s{i}", b) for i in range(10)]
    for s in servers:
        for u in range(100):
            s.connect(f"u{u}")
    out["publicar_para_1000_clientes_em_10_servidores_us"] = us(lambda: servers[0].send("oi"), 300)
    return out


# ---- 6. contenção --------------------------------------------------------------------------------------------------------------------------------
def contencao():
    path = os.path.join(TMP, "t.db")
    out = {"estoque_20_8_threads_x_10_tentativas": {}}
    for strat in ("naive", "pessimistic", "atomic", "optimistic"):
        runs = []
        for _ in range(3):
            C.open_db(path, 20)
            r = C.run_buyers(path, strat, 8, 10)
            runs.append({"vendidos": r["sold"], "estoque_final": r["stock_left"], "tentativas_extras": r["retries"]})
        out["estoque_20_8_threads_x_10_tentativas"][strat] = med(runs)
    out["vazao_200_compras_estoque_grande"] = {}
    for threads in (2, 8, 32):
        row = {}
        for strat in ("pessimistic", "atomic", "optimistic"):
            runs = []
            for _ in range(3):
                C.open_db(path, 10_000)
                r = C.run_buyers(path, strat, threads, 200 // threads if threads != 32 else 6)
                runs.append({"compras_por_s": r["sold"] / r["seconds"], "retries_por_compra": r["retries"] / r["sold"]})
            row[strat] = med(runs)
        out["vazao_200_compras_estoque_grande"][f"{threads}_threads"] = row
    return out


# ---- 7. idempotência -------------------------------------------------------------------------------------------------------------------------
def idempotencia():
    out = {"modelo": "1.000 pagamentos, até 4 tentativas, pedido perdido com 10% e resposta perdida com 20% por tentativa (suposição do experimento)"}
    out["sem_chave"] = I.run_clients(I.PaymentAPI(use_keys=False), 1000, 0.1, 0.2, 4, False)
    out["com_chave"] = I.run_clients(I.PaymentAPI(), 1000, 0.1, 0.2, 4, True)
    out["so_resposta_perdida_30pct"] = {"sem_chave": I.run_clients(I.PaymentAPI(use_keys=False), 1000, 0.0, 0.3, 4, False),
                                        "com_chave": I.run_clients(I.PaymentAPI(), 1000, 0.0, 0.3, 4, True)}
    # simultâneas: 16 threads, mesma chave, 20 repetições
    totals = {"cobrancas": 0, "http_200": 0, "http_409": 0}
    for _ in range(20):
        api = I.PaymentAPI(work_s=0.01)
        res = []
        ts = [threading.Thread(target=lambda: res.append(api.charge({"cliente": "z", "valor": 1}, "k")[0])) for _ in range(16)]
        [t.start() for t in ts]; [t.join() for t in ts]
        totals["cobrancas"] += len(api.charges); totals["http_200"] += res.count(200); totals["http_409"] += res.count(409)
    out["16_threads_mesma_chave_20_repeticoes"] = totals
    api0, api1 = I.PaymentAPI(use_keys=False), I.PaymentAPI()
    n = [0]
    def with_key():
        n[0] += 1
        api1.charge({"cliente": "c", "valor": 1}, f"k{n[0]}")
    out["custo_por_cobranca_us"] = {"sem_chave": us(lambda: api0.charge({"cliente": "c", "valor": 1}), 20_000, 3), "com_chave": us(with_key, 20_000, 3),
                                    "repeticao_com_chave_existente": us(lambda: api1.charge({"cliente": "c", "valor": 1}, "k1"), 20_000, 3)}
    tracemalloc.start()
    base = tracemalloc.get_traced_memory()[0]
    api = I.PaymentAPI()
    for i in range(20_000):
        api.charge({"cliente": "c", "valor": 1}, f"k{i}")
    out["memoria_do_registro_de_chaves_bytes_por_chave"] = (tracemalloc.get_traced_memory()[0] - base) / 20_000
    tracemalloc.stop()
    # workflow que cai depois do efeito e antes de gravar o passo
    out["workflow_cai_depois_do_efeito_cobrancas"] = {}
    for use_key in (False, True):
        api = I.PaymentAPI(use_keys=use_key)
        wf = W.DurableWorkflow(sqlite3.connect(":memory:"), [("cobrar", lambda s, api=api, uk=use_key: (api.charge({"cliente": "c1", "valor": 10}, "pedido-9:cobrar" if uk else None), s)[1])])
        wf.start("pedido-9", {})
        try:
            wf.run("pedido-9", crash_before_record=0)
        except W.Crash:
            pass
        wf.run("pedido-9")
        out["workflow_cai_depois_do_efeito_cobrancas"]["com_chave" if use_key else "sem_chave"] = len(api.charges)
    return out


# ---- 8. workflow ------------------------------------------------------------------------------------------------------------------------------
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


# ---- 9. sobrecarga ---------------------------------------------------------------------------------------------------------------------------
def sobrecarga():
    out = {"modelo": "4 workers de 10 ms cada (capacidade teórica de 400 por s), 3 s de oferta, prazo do cliente de 500 ms, mediana de 3 execuções"}
    out["abaixo_da_capacidade_300_por_s_fila_ilimitada"] = repeat(3, lambda: SO.run(300, 3.0, 4, 0.01, None, 0.5))
    out["acima_da_capacidade_600_por_s"] = {}
    for label, mq in (("fila_ilimitada", None), ("fila_512", 512), ("fila_128", 128), ("fila_32", 32), ("fila_8", 8)):
        out["acima_da_capacidade_600_por_s"][label] = repeat(3, lambda mq=mq: SO.run(600, 3.0, 4, 0.01, mq, 0.5))
    return out


cpu_model = next((l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")), "?")
R_ = {"ambiente": {"python": platform.python_version(), "so": platform.platform(), "cpus": os.cpu_count(), "cpu": cpu_model,
                   "load_average_inicial": os.getloadavg()}}
for nome, fn in (("rate_limit", rate_limit), ("balanceamento", balanceamento), ("resiliencia", resiliencia), ("tarefas", tarefas),
                 ("tempo_real", tempo_real), ("contencao", contencao), ("idempotencia", idempotencia), ("workflow", workflow),
                 ("sobrecarga", sobrecarga)):
    R_[nome] = secao(nome, fn)
R_["ambiente"]["load_average_por_secao"] = LOAD
shutil.rmtree(TMP, ignore_errors=True)
json.dump(R_, open("resultados.json", "w"), indent=1, ensure_ascii=False)
print("ok")
