"""Medições do artigo "Como um sistema guarda, encontra e entrega dados". Rode: python3 medir.py (gera resultados.json).
Os bancos em arquivo são criados no diretório do usuário (disco de verdade, não tmpfs). Confira `uptime` antes."""
import hashlib, http.client, json, os, platform, random, shutil, sqlite3, tempfile, threading, time, timeit, tracemalloc
from collections import Counter

import arquivos as A
import bloom as B
import escritas as E
import ids as I
import leituras as L
import paginacao as P
import particao as Pa
import math, uuid, statistics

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




# ================= particionamento =================
def particao():
    out = {}
    keys = [f"chave{i}" for i in range(50_000)]
    trials = 10
    cfg = {"hash_mod_n": None, "anel_1_no_virtual": 1, "anel_10_nos_virtuais": 10, "anel_100_nos_virtuais": 100, "anel_1000_nos_virtuais": 1000}
    moved = {k: [] for k in cfg}
    imb = {k: [] for k in cfg}
    for t in range(trials):
        names8 = [f"t{t}-n{i}" for i in range(8)]
        names9 = names8 + [f"t{t}-n8"]
        for label, v in cfg.items():
            if v is None:
                moved[label].append(Pa.fraction_moved(keys, lambda k: Pa.mod_node(k, 8), lambda k: Pa.mod_node(k, 9)))
                imb[label].append(Pa.imbalance(Pa.loads(keys, lambda k: Pa.mod_node(k, 8)), 8))
            else:
                r8, r9 = Pa.HashRing(names8, v), Pa.HashRing(names9, v)
                moved[label].append(Pa.fraction_moved(keys, r8.get, r9.get))
                imb[label].append(Pa.imbalance(Pa.loads(keys, r8.get), 8))
    out["chaves"] = len(keys)
    out["tentativas_com_nomes_de_no_diferentes"] = trials
    out["ideal_fracao_movida_8_para_9"] = 1 / 9
    out["fracao_de_chaves_que_mudam_de_no_8_para_9"] = {k: {"media": statistics.mean(v), "max": max(v)} for k, v in moved.items()}
    out["desequilibrio_8_nos"] = {k: {"media": statistics.mean(v), "max": max(v)} for k, v in imb.items()}
    ring = Pa.HashRing([f"n{i}" for i in range(8)], 1000)
    out["busca_no_anel_8000_pontos_us"] = us(lambda: ring.get("chave123"), 50_000)
    out["busca_hash_mod_us"] = us(lambda: Pa.mod_node("chave123", 8), 50_000)
    return out


# ================= bloom =================
def bloom():
    out = {"n_chaves": 100_000}
    n = out["n_chaves"]
    present = [f"c{i:07d}" for i in range(n)]
    absent = [f"zz{i}" for i in range(200_000)]
    out["falso_positivo"] = {}
    for bpk in (4, 8, 10, 16):
        bf = B.BloomFilter(n, bpk)
        for k in present:
            bf.add(k)
        fp = sum(k in bf for k in absent) / len(absent)
        out["falso_positivo"][f"{bpk}_bits_por_chave"] = {"k": bf.k, "tamanho_kb": bf.size_bytes / 1024, "real": fp,
                                                         "teorica": B.theoretical_fpr(n, bf.m, bf.k), "falsos_negativos": sum(k not in bf for k in present[:20000])}
    # leituras ao banco evitadas para chaves que não existem
    p = os.path.join(TMP, "bloom.db")
    L.make_urls_db(p, n, True)
    c = sqlite3.connect(p)
    bf = B.BloomFilter(n, 10)
    for k in present:
        bf.add(k)
    q = absent[:100_000]
    reads = {"n": 0}
    def db_lookup(k):
        reads["n"] += 1
        return L.lookup(c, k)
    t0 = time.perf_counter()
    for k in q:
        db_lookup(k)
    t_sem = (time.perf_counter() - t0) / len(q) * 1e6
    sem_leituras = reads["n"]
    reads["n"] = 0
    t0 = time.perf_counter()
    for k in q:
        if k in bf:
            db_lookup(k)
    t_com = (time.perf_counter() - t0) / len(q) * 1e6
    out["chaves_inexistentes_consultadas"] = {"consultas": len(q), "leituras_ao_banco_sem_filtro": sem_leituras,
        "leituras_ao_banco_com_filtro_10_bits": reads["n"], "us_por_consulta_sem_filtro": t_sem, "us_por_consulta_com_filtro": t_com}
    out["checagem_no_filtro_us"] = {"chave_ausente": us(lambda: "zz1" in bf, 50_000), "chave_presente": us(lambda: "c0000001" in bf, 50_000)}
    # custo de um banco com latência: a mesma conta, com a consulta custando X (modelo)
    c.close()
    return out


# ================= paginação =================
def paginacao():
    out = {}
    n = 1_000_000
    p = os.path.join(TMP, "pag.db")
    t0 = time.perf_counter()
    db = P.make_items_db(p, n)
    out["linhas"] = n
    out["tempo_para_montar_s"] = time.perf_counter() - t0
    size = 50
    offsets = (0, 10_000, 100_000, 500_000, 950_000)
    out["pagina_de_50_us_por_ordem_por_id"] = {}
    out["pagina_de_50_us_por_ordem_por_score_id"] = {}
    for off in offsets:
        a = us(lambda: P.page_offset(db, off, size), 5, 5)
        k = us(lambda: P.page_keyset(db, off, size), 200, 5)
        out["pagina_de_50_us_por_ordem_por_id"][str(off)] = {"offset": a, "cursor": k}
        cur = P.page_offset_score(db, max(off - 1, 0), 1)[0] if off else (-1, -1)
        a = us(lambda: P.page_offset_score(db, off, size), 5, 5)
        k = us(lambda: P.page_keyset_score(db, cur, size), 200, 5)
        out["pagina_de_50_us_por_ordem_por_score_id"][str(off)] = {"offset": a, "cursor": k}
    db.close()
    # linhas repetidas e perdidas
    N, page = 10_000, 100
    exp = set(range(1, N + 1))
    res = {"itens": N, "tamanho_da_pagina": page, "paginas": N // page}
    for nome, mut in (("5_itens_novos_entre_paginas", P.insert_new(5)), ("3_itens_ja_vistos_apagados_entre_paginas", P.delete_newest(3))):
        r = {}
        for modo, cur in (("offset", False), ("cursor", True)):
            d = P.feed_db(N)
            seen = P.read_feed(d, page, mut, cur)
            existing = {x[0] for x in d.execute("select id from feed")}
            dup = len(seen) - len(set(seen))
            lost = len(existing - set(seen)) if nome.startswith("3") else len(exp - set(seen))
            r[modo] = {"repetidos": dup, "perdidos": lost}
        res[nome] = r
    out["feed_com_mudancas_entre_paginas"] = res
    return out


# ================= IDs =================
def ids():
    out = {}
    N = 1_000_000
    sf = I.Snowflake(1)
    gen = {"uuid4": lambda: uuid.uuid4(), "uuid7": I.uuid7, "snowflake": sf.next}
    out["geracao_us_por_id"] = {k: us(f, 50_000) for k, f in gen.items()}
    # snowflake sob threads: unicidade e ordem por thread
    sf2 = I.Snowflake(2)
    res = []
    def work():
        res.append([sf2.next() for _ in range(50_000)])
    ts = [threading.Thread(target=work) for _ in range(8)]
    t0 = time.perf_counter()
    [t.start() for t in ts]; [t.join() for t in ts]
    dt = time.perf_counter() - t0
    allids = [x for l in res for x in l]
    out["snowflake_8_threads"] = {"ids": len(allids), "unicos": len(set(allids)), "threads_com_ordem_crescente": sum(l == sorted(l) for l in res), "ids_por_s": len(allids) / dt}
    variants = {}
    base = [uuid.uuid4().bytes for _ in range(N)]
    variants["uuid4_16_bytes"] = ("blob", base)
    variants["uuid4_texto_36"] = ("text", [str(uuid.UUID(bytes=b)) for b in base])
    variants["uuid7_16_bytes"] = ("blob", [I.uuid7().bytes for _ in range(N)])
    variants["snowflake_8_bytes"] = ("integer", [sf.next() for _ in range(N)])
    variants["autoincremento"] = ("auto", None)
    def deslocamento_maximo(keys):
        """Quanto, no máximo, um ID está longe da posição que teria se a lista estivesse ordenada."""
        order = sorted(range(len(keys)), key=keys.__getitem__)
        return max(abs(rank - pos) for rank, pos in enumerate(order))
    out["deslocamento_maximo_de_um_id_em_posicoes_de_1m"] = {k: deslocamento_maximo(v[1]) for k, v in variants.items() if v[1] is not None}
    out["deslocamento_maximo_de_um_id_em_posicoes_de_1m"]["autoincremento"] = 0
    out["insercao_1m_linhas"] = {}
    variants["uuid4_16_bytes_cache_200mb"] = ("blob", base)
    for nome, (tipo, keys) in variants.items():
        path = os.path.join(TMP, f"ids_{nome}.db")
        db = sqlite3.connect(path, isolation_level=None)
        if nome.endswith("cache_200mb"):
            db.execute("pragma cache_size = -200000")
        if tipo == "auto":
            db.execute("create table t (id integer primary key autoincrement, body text)")
        else:
            db.execute(f"create table t (id {tipo} primary key, body text) without rowid")
        chunk_times = []
        t_total = time.perf_counter()
        for start in range(0, N, 100_000):
            t0 = time.perf_counter()
            for b in range(start, start + 100_000, 10_000):
                db.execute("begin")
                if tipo == "auto":
                    db.executemany("insert into t(body) values (?)", (("x" * 20,) for _ in range(10_000)))
                else:
                    db.executemany("insert into t values (?, ?)", ((k, "x" * 20) for k in keys[b:b + 10_000]))
                db.execute("commit")
            chunk_times.append(100_000 / (time.perf_counter() - t0))
        total = time.perf_counter() - t_total
        db.close()
        out["insercao_1m_linhas"][nome] = {"linhas_por_s": N / total, "primeiras_100k_por_s": chunk_times[0], "ultimas_100k_por_s": chunk_times[-1],
                                           "arquivo_mb": os.path.getsize(path) / 1e6, "bytes_por_linha": os.path.getsize(path) / N}
        os.remove(path)
    return out



R = {"ambiente": {"python": platform.python_version(), "sqlite": sqlite3.sqlite_version, "so": platform.platform(), "cpus": os.cpu_count(),
                  "cpu": next((l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")), "?"),
                  "load_average_inicio": os.getloadavg()}}
if R["ambiente"]["load_average_inicio"][0] > 4:
    raise SystemExit(f"load alto: {R['ambiente']['load_average_inicio']}")
for nome, fn in (("leituras", leituras), ("escritas", escritas), ("particao", particao), ("bloom", bloom), ("paginacao", paginacao), ("ids", ids), ("arquivos", arquivos)):
    R[nome] = fn()
    R["ambiente"][f"load_average_apos_{nome}"] = os.getloadavg()
shutil.rmtree(TMP, ignore_errors=True)
json.dump(R, open("resultados.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(R, indent=1, ensure_ascii=False))
