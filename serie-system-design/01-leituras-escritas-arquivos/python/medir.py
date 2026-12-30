"""Medições do artigo 1 de system design. Rode: python3 medir.py  (gera resultados.json; leva cerca de 1 minuto)
Os bancos em arquivo são criados no diretório do usuário (disco de verdade, não tmpfs)."""
import hashlib, http.client, json, os, platform, random, shutil, sqlite3, tempfile, threading, time, timeit, tracemalloc
from collections import Counter

import arquivos as A
import escritas as E
import leituras as L

TMP = tempfile.mkdtemp(dir=os.path.expanduser("~"), prefix="sysdesign_")


def us(fn, number, rounds=5):
    return min(timeit.timeit(fn, number=number) / number * 1e6 for _ in range(rounds))


# ================= leituras =================
def leituras():
    out = {}
    n = 100_000
    for idx in (False, True):
        p = os.path.join(TMP, f"u{idx}.db")
        L.make_urls_db(p, n, idx)
        c = sqlite3.connect(p)
        out["consulta_sem_indice_us" if not idx else "consulta_com_indice_us"] = us(lambda: L.lookup(c, "c0099999"), 20 if not idx else 20_000, 3)
        c.close()
    p = os.path.join(TMP, "uTrue.db")
    c = sqlite3.connect(p)
    out["conexao_reaproveitada_us"] = us(lambda: L.lookup(c, "c0050000"), 20_000)
    def nova():
        cc = sqlite3.connect(p)
        L.lookup(cc, "c0050000")
        cc.close()
    out["conexao_nova_por_consulta_us"] = us(nova, 2000, 3)
    # cache-aside com chaves zipf
    keys = L.zipf_keys(n, 200_000)
    out["cache"] = {}
    for label, cap in (("sem_cache", 0), ("1_por_cento", n // 100), ("10_por_cento", n // 10)):
        cache = L.CacheAside(cap) if cap else None
        loader = lambda k: L.lookup(c, k)
        t0 = time.perf_counter()
        for k in keys:
            cache.get(k, loader) if cache else loader(k)
        dt = (time.perf_counter() - t0) / len(keys) * 1e6
        out["cache"][label] = {"us_por_requisicao": dt, "taxa_de_acerto": (cache.hits / len(keys)) if cache else 0.0}
    # stampede
    def stampede(cls):
        loads = []
        def loader(k):
            loads.append(k); time.sleep(0.03); return "v"
        cc = cls()
        ts = [threading.Thread(target=lambda: cc.get("k", loader)) for _ in range(40)]
        [t.start() for t in ts]; [t.join() for t in ts]
        return len(loads)
    out["stampede_cargas_de_40_requisicoes"] = {"sem_protecao": stampede(L.NaiveCache), "single_flight": stampede(L.SingleFlightCache)}
    # réplica: fração de leituras velhas logo após a escrita
    out["replica_leitura_velha"] = {}
    rnd = random.Random(5)
    for lag in (0.005, 0.02, 0.1):
        stale = stale_sticky = 0
        trials = 60
        for i in range(trials):
            s = L.ReplicatedStore(lag)
            st = L.StickyReader(s, window_s=0.2)
            d = rnd.uniform(0, 0.05)
            st.write("u", "k", "v")
            time.sleep(d)
            stale += s.read_replica("k") is None
            stale_sticky += st.read("u", "k") is None
        out["replica_leitura_velha"][f"atraso_{int(lag * 1000)}ms"] = {"sem_regra": stale / trials, "com_leitura_do_primario": stale_sticky / trials}
        time.sleep(0.15)
    return out


# ================= escritas =================
def escritas():
    out = {"lote_eventos_por_s": {}}
    for batch, n in ((1, 600), (10, 3000), (100, 20000), (1000, 50000)):
        db = E.open_events_db(os.path.join(TMP, f"e{batch}.db"))
        rows = [(i, "click") for i in range(n)]
        t0 = time.perf_counter()
        E.insert_in_batches(db, rows, batch)
        out["lote_eventos_por_s"][f"lote_{batch}"] = n / (time.perf_counter() - t0)
        db.close()
    keys = E.skewed_keys(1000, 200_000)
    uniform = [f"user{i % 1000}" for i in range(200_000)]
    hot = {k for k, _ in Counter(keys).most_common(5)}
    out["desequilibrio_8_shards"] = {"chaves_uniformes": E.imbalance(E.shard_loads(uniform, 8)),
                                     "chaves_enviesadas": E.imbalance(E.shard_loads(keys, 8)),
                                     "enviesadas_com_sal_nas_5_mais_quentes": E.imbalance(E.shard_loads(keys, 8, salt=8, hot=hot)),
                                     "participacao_da_chave_mais_quente": Counter(keys).most_common(1)[0][1] / len(keys)}
    out["fila_produtor_400_consumidor_200_por_s"] = {"sem_limite": E.run_producer_consumer(0, 400, 200, 1.5),
                                                      "limite_20": E.run_producer_consumer(20, 400, 200, 1.5)}
    ks = [f"k{i % 1000}" for i in range(200_000)]
    d1 = sqlite3.connect(":memory:", isolation_level=None); d1.execute("create table counters (k text primary key, n integer)")
    t0 = time.perf_counter(); E.count_per_event(d1, ks); t1 = time.perf_counter() - t0
    d2 = sqlite3.connect(":memory:", isolation_level=None); d2.execute("create table counters (k text primary key, n integer)")
    t0 = time.perf_counter(); w = E.count_aggregated(d2, ks, 20_000); t2 = time.perf_counter() - t0
    out["agregacao_local_200k_eventos"] = {"gravacao_por_evento_ms": t1 * 1000, "agregada_ms": t2 * 1000, "gravacoes_agregadas": w, "gravacoes_por_evento": len(ks)}
    return out


# ================= arquivos =================
def arquivos():
    out = {}
    total = 64 * (1 << 20)
    for mode in ("memoria", "streaming"):
        srv, host, res = A.serve_upload(mode)
        tracemalloc.start()
        t0 = time.perf_counter()
        A.post_stream(host, total)
        dt = time.perf_counter() - t0
        out[f"upload_64mb_{mode}"] = {"pico_de_memoria_mb": tracemalloc.get_traced_memory()[1] / 1e6, "mb_por_s": 64 / dt}
        tracemalloc.stop()
        srv.shutdown()
    # tamanho da parte: um POST por parte, conexão reaproveitada
    srv, host, res = A.serve_upload("streaming")
    out["tamanho_da_parte_mb_por_s"] = {}
    for size in (64 << 10, 1 << 20, 8 << 20):
        conn = http.client.HTTPConnection(host, timeout=60)
        body = b"x" * size
        t0 = time.perf_counter()
        for _ in range(total // size):
            conn.request("POST", "/upload", body, {"Content-Length": str(size)})
            conn.getresponse().read()
        out["tamanho_da_parte_mb_por_s"][f"{size >> 10}_kb"] = 64 / (time.perf_counter() - t0)
        conn.close()
    srv.shutdown()
    data = os.urandom(8 << 20)
    out["bytes_enviados_8mb_mais_falha"] = {}
    for frac in (0.5, 0.9, 0.99):
        w = A.upload_whole(data, int(len(data) * frac), {})
        r = A.upload_resumable(data, 256 << 10, int(len(data) * frac), A.ChunkStore())
        out["bytes_enviados_8mb_mais_falha"][f"queda_em_{int(frac * 100)}_por_cento"] = {"sem_partes_mb": w / (1 << 20), "em_partes_mb": r / (1 << 20)}
    sec = b"segredo"
    u = A.sign_url("/files/a.mp4", 10**10, sec)
    out["url_assinada_us"] = {"assinar": us(lambda: A.sign_url("/files/a.mp4", 10**10, sec), 50_000), "verificar": us(lambda: A.verify_url(u, sec, 1), 50_000)}
    return out


R = {"ambiente": {"python": platform.python_version(), "so": platform.platform(), "cpus": os.cpu_count()}}
for nome, fn in (("leituras", leituras), ("escritas", escritas), ("arquivos", arquivos)):
    R[nome] = fn()
shutil.rmtree(TMP, ignore_errors=True)
json.dump(R, open("resultados.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(R, indent=1, ensure_ascii=False))
