"""Medições do artigo 3 (arquitetura). Rode: python3 medir.py  (gera resultados.json)
A parte de sinais do Django só roda se o Django estiver instalado."""
import json, platform, random, threading, time, timeit

import eventos as e


def us(fn, number, rounds=5):
    return min(timeit.timeit(fn, number=number) / number * 1e6 for _ in range(rounds))


def custo_do_outbox(n=2000):
    out = {}
    for label, fn in (("pedido_sem_outbox_us", lambda db, i: db.execute("insert into orders (id, status) values (?, 'placed')", (i,))),
                      ("pedido_com_outbox_us", lambda db, i: e.place_outbox(db, i))):
        best = 1e9
        for _ in range(5):
            db = e.new_db()
            t0 = time.perf_counter()
            for i in range(n):
                fn(db, i)
            best = min(best, (time.perf_counter() - t0) / n * 1e6)
        out[label] = best
    return out


def vazao_do_relay(n=5000):
    out = {}
    for batch in (1, 10, 100):
        db, br = e.new_db(), e.Broker()
        db.execute("begin")
        for i in range(n):
            db.execute("insert into outbox (order_id, type, payload) values (?, 'OrderPlaced', '{}')", (i,))
        db.execute("commit")
        t0 = time.perf_counter()
        while e.relay(db, br, batch=batch):
            pass
        out[f"eventos_por_s_lote_{batch}"] = n / (time.perf_counter() - t0)
    return out


def custo_do_consumidor(n=3000):
    out = {}
    for dedup in (False, True):
        db = e.new_db()
        evs = [{"order_id": i, "event_id": f"e{i}"} for i in range(n)]
        t0 = time.perf_counter()
        for ev in evs:
            e.handle_email(db, ev, dedup)
        out[f"consumidor_{'com' if dedup else 'sem'}_dedup_us"] = (time.perf_counter() - t0) / n * 1e6
    db = e.new_db()
    for i in range(n):
        e.handle_email(db, {"order_id": i, "event_id": f"e{i}"}, True)
    t0 = time.perf_counter()
    for i in range(n):                                  # segunda passada: tudo duplicado, descartado
        e.handle_email(db, {"order_id": i, "event_id": f"e{i}"}, True)
    out["duplicado_descartado_us"] = (time.perf_counter() - t0) / n * 1e6
    return out


def latencia_fim_a_fim(intervalo_ms: int, n=30):
    """Pedido commitado -> efeito do consumidor, com um relay que consulta o outbox a cada `intervalo_ms`."""
    db = e.new_db(check_same_thread=False)
    db_raw = db
    lock = threading.Lock()
    br = e.Broker()
    stop = threading.Event()
    done_at: dict[int, float] = {}

    def loop():
        while not stop.is_set():
            with lock:
                e.relay(db_raw, br)
                while True:
                    m = br.receive()
                    if m is None:
                        break
                    e.handle_email(db_raw, m["body"], True)
                    br.ack(m)
                    done_at[m["body"]["order_id"]] = time.perf_counter()
            time.sleep(intervalo_ms / 1000)

    th = threading.Thread(target=loop, daemon=True)
    th.start()
    rnd = random.Random(1)
    start = {}
    for i in range(n):
        time.sleep(rnd.uniform(0.0, intervalo_ms / 1000 * 1.3))
        with lock:
            e.place_outbox(db_raw, i)
            start[i] = time.perf_counter()
    time.sleep(intervalo_ms / 1000 * 2 + 0.1)
    stop.set()
    th.join()
    lat = [(done_at[i] - start[i]) * 1000 for i in start if i in done_at]
    lat.sort()
    return {"media_ms": sum(lat) / len(lat), "p95_ms": lat[int(len(lat) * 0.95) - 1], "n": len(lat)}


def sinais_do_django():
    try:
        from django.dispatch import Signal
    except ImportError:
        return None
    import django
    from django.conf import settings
    if not settings.configured:
        settings.configure()
    sig = Signal()
    calls = []
    fns = [lambda sender, **kw: calls.append(1) for _ in range(3)]
    for f in fns:
        sig.connect(f, weak=False)
    def direct():
        for f in fns:
            f(None)
    return {"django": django.__version__, "tres_funcoes_diretas_us": us(direct, 100_000),
            "signal_send_3_receptores_us": us(lambda: sig.send(sender="x"), 50_000),
            "signal_send_robust_3_receptores_us": us(lambda: sig.send_robust(sender="x"), 50_000)}


R = {"ambiente": {"python": platform.python_version(), "so": platform.platform()},
     "outbox": custo_do_outbox(), "relay": vazao_do_relay(), "consumidor": custo_do_consumidor(),
     "latencia_fim_a_fim": {f"intervalo_{i}ms": latencia_fim_a_fim(i) for i in (10, 50, 200)},
     "sinais_django": sinais_do_django()}
json.dump(R, open("resultados.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(R, indent=1, ensure_ascii=False))
