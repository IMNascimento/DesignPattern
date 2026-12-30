import os, tempfile, threading, time
import tarefas as T, tempo_real as R, contencao as C, workflow as W

# ===== tarefas longas
st = T.JobStore(max_attempts=3, visibility_s=10, backoff_base_s=1)
t0 = time.perf_counter()
jid = st.submit({"video": "a.mp4"})
assert time.perf_counter() - t0 < 0.01 and st.status(jid)["status"] == "pending"      # responde na hora
assert st.submit({"video": "a.mp4"}, key="up-1") == st.submit({"video": "a.mp4"}, key="up-1") != jid   # idempotência por chave
assert T.worker_step(st, lambda p: "ok:" + p["video"], now=0) is True
assert st.status(jid) == {"status": "done", "attempts": 1, "result": "ok:a.mp4"}

# worker que morre: o job volta depois do visibility timeout
st = T.JobStore(visibility_s=10)
jid = st.submit("x")
assert st.claim(now=0) is not None                         # worker pegou e "morreu" (nunca confirma)
assert st.claim(now=5) is None                             # ainda dentro do prazo
j2 = st.claim(now=11)                                      # prazo vencido: reentrega
assert j2 is not None and j2[0] == jid and j2[1]["attempts"] == 2

# heartbeat estende o prazo
st = T.JobStore(visibility_s=10)
jid = st.submit("x"); st.claim(now=0); st.heartbeat(jid, now=8)
assert st.claim(now=11) is None and st.claim(now=19) is not None

# falha com recuo exponencial e fila de mortos
st = T.JobStore(max_attempts=3, backoff_base_s=1)
jid = st.submit("bad")
def boom(p): raise ValueError("x")
assert T.worker_step(st, boom, now=0) and st.status(jid)["status"] == "pending"
assert not T.worker_step(st, boom, now=0.5)                # recuo de 1 s: ainda não está disponível
assert T.worker_step(st, boom, now=1.0)                    # 2ª tentativa; novo recuo de 2 s
assert not T.worker_step(st, boom, now=2.5)
assert T.worker_step(st, boom, now=3.0)                    # 3ª tentativa falha: vai para a fila de mortos
assert st.status(jid)["status"] == "dead" and st.status(jid)["attempts"] == 3

# ===== tempo real
log = R.EventLog()
srv, host = R.serve(log)
for kind in ("poll", "longpoll", "sse"):
    out, stop = [], threading.Event()
    th = threading.Thread(target={"poll": lambda: R.client_poll(host, 0.05, 3, out, stop), "longpoll": lambda: R.client_longpoll(host, 3, out, stop), "sse": lambda: R.client_sse(host, 3, out, stop)}[kind])
    th.start(); time.sleep(0.2)
    base = len(log.events)
    for i in range(3):
        log.publish(i); time.sleep(0.08)
    th.join(timeout=5); stop.set()
    assert len(out) >= 3 or kind == "poll", (kind, out)
    log.events.clear()
srv.shutdown()
# vários servidores
a, b = R.ChatServer("A"), R.ChatServer("B")
ia = a.connect("ana"); b.send("oi")
assert ia == []                                            # sem broker, o evento de B não chega a quem está em A
br = R.Broker()
a, b = R.ChatServer("A", br), R.ChatServer("B", br)
ia = a.connect("ana"); b.send("oi")
assert ia == ["oi"]

# ===== contenção
d = tempfile.mkdtemp()
path = os.path.join(d, "t.db")
C.open_db(path, 20)
r = C.run_buyers(path, "naive", 8, 10)
assert r["sold"] > 20, r                                  # vendeu mais ingressos do que existiam
for strat in ("pessimistic", "atomic", "optimistic"):
    C.open_db(path, 20)
    r = C.run_buyers(path, strat, 8, 10)
    assert r["sold"] == 20 and r["stock_left"] == 0, (strat, r)
# reserva com prazo
C.open_db(path, 1)
c = C.conn(path)
assert C.reserve(c, "ana", now=0, ttl_s=10) is True and C.reserve(c, "bia", now=1, ttl_s=10) is False
assert C.release_expired(c, now=5) == 0 and C.stock_of(path) == 0
assert C.release_expired(c, now=11) == 1 and C.stock_of(path) == 1           # ana não confirmou: o ingresso volta
assert C.reserve(c, "bia", now=12, ttl_s=10) is True and C.confirm(c, "bia", now=13) is True
assert C.release_expired(c, now=100) == 0                                     # confirmada não expira

# ===== workflow durável
import sqlite3
db = sqlite3.connect(":memory:")
calls = []
steps = [("cobrar", lambda s: (calls.append("cobrar"), {**s, "pago": True})[1]),
         ("reservar", lambda s: (calls.append("reservar"), {**s, "reservado": True})[1]),
         ("enviar", lambda s: (calls.append("enviar"), {**s, "enviado": True})[1])]
wf = W.DurableWorkflow(db, steps)
wf.start("pedido-1", {"id": 1})
try:
    wf.run("pedido-1", crash_after_step=1); raise SystemExit("deveria cair")
except W.Crash:
    pass
assert calls == ["cobrar", "reservar"]
out = wf.run("pedido-1")                                  # retoma
assert calls == ["cobrar", "reservar", "enviar"] and out == {"id": 1, "pago": True, "reservado": True, "enviado": True}
assert wf.run("pedido-1") == out and len(calls) == 3      # já concluído: não repete nada


# ===== workflow + idempotência: queda depois do efeito e antes de gravar
import idempotencia as I
for use_key in (False, True):
    api = I.PaymentAPI(use_keys=use_key)
    db2 = sqlite3.connect(":memory:")
    wf2 = W.DurableWorkflow(db2, [("cobrar", lambda s, api=api, uk=use_key: (api.charge({"cliente": "c1", "valor": 10}, "pedido-9:cobrar" if uk else None), s)[1])])
    wf2.start("pedido-9", {})
    try:
        wf2.run("pedido-9", crash_before_record=0); raise SystemExit("deveria cair")
    except W.Crash:
        pass
    wf2.run("pedido-9")                                        # a retomada repete o passo, já que ele não foi gravado
    assert len(api.charges) == (1 if use_key else 2), (use_key, len(api.charges))

# ===== rate limiting
import limitadores as L
from limitadores import max_in_any_window
def drive(lim, times):
    ok = [t for t in times if lim.allow(t)]
    return ok
burst = [0.9 + i / 1000 for i in range(200)]                  # 200 pedidos entre 0,9 s e 1,1 s: atravessa a virada da janela
assert len(drive(L.FixedWindow(100, 1.0), burst)) == 200      # o problema da borda: 2x o limite em 0,2 s
assert len(drive(L.SlidingWindowLog(100, 1.0), burst)) == 100
assert len(drive(L.SlidingWindowCounter(100, 1.0), burst)) <= 110
tb = L.TokenBucket(rate=100, capacity=100)
got = drive(tb, burst)
assert 100 <= len(got) <= 121
assert not L.TokenBucket(1, 1).allow(0.0, cost=2)
b = L.TokenBucket(rate=10, capacity=1)
assert b.allow(0.0) and not b.allow(0.05) and b.allow(0.1)    # 10 fichas por segundo: uma a cada 0,1 s
f = L.FixedWindow(2, 1.0)
assert f.allow(0.1) and f.allow(0.2) and not f.allow(0.3) and f.allow(1.0)
sw = L.SlidingWindowLog(2, 1.0)
assert sw.allow(0.0) and sw.allow(0.5) and not sw.allow(0.9) and sw.allow(1.0) and not sw.allow(1.1)
# com threads e relógio congelado: o limite é exato
for mk in (lambda: L.FixedWindow(100), lambda: L.SlidingWindowLog(100), lambda: L.SlidingWindowCounter(100), lambda: L.TokenBucket(1, 100)):
    lim, n = mk(), [0]
    lk = threading.Lock()
    def hammer():
        for _ in range(500):
            if lim.allow(5.0):
                with lk: n[0] += 1
    ts = [threading.Thread(target=hammer) for _ in range(8)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert n[0] == 100, (type(lim).__name__, n[0])

# ===== balanceamento
import balanceamento as B
slow = [0.01, 0.01, 0.01, 0.04]
rr = B.simulate("round_robin", slow, 240, 10, seed=1)
lc = B.simulate("least_connections", slow, 240, 10, seed=1)
assert lc["p99_ms"] * 10 < rr["p99_ms"]
assert abs(rr["parte_por_servidor"][3] - 0.25) < 0.01 and lc["parte_por_servidor"][3] < 0.15
assert B.hash_key("user-1", 4) == B.hash_key("user-1", 4)     # a mesma chave vai sempre ao mesmo servidor

# ===== circuit breaker, retry e timeout
import resiliencia as RS
t = {"v": 0.0}
down = {"v": True}
def svc():
    if down["v"]: raise ConnectionError
    return "ok"
br = RS.CircuitBreaker(failure_threshold=3, reset_timeout_s=5)
for _ in range(3):
    try: br.call(svc, 0.0)
    except ConnectionError: pass
assert br.state == "open"
try: br.call(svc, 1.0); raise SystemExit("deveria falhar rápido")
except RS.CircuitOpen: pass
try: br.call(svc, 5.0)                                         # meio-aberto: uma sonda, que falha
except ConnectionError: pass
assert br.state == "open"
down["v"] = False
try: br.call(svc, 6.0); raise SystemExit("ainda aberto")
except RS.CircuitOpen: pass
assert br.call(svc, 10.0) == "ok" and br.state == "closed"
assert RS.layered_calls(3, 3) == 27 and RS.layered_calls(1, 3) == 3
waits = []
calls = [0]
def flaky():
    calls[0] += 1
    if calls[0] < 4: raise ConnectionError
    return "ok"
import random
assert RS.retry(flaky, 5, base_s=1, jitter=False, sleep=waits.append) == "ok" and waits == [1, 2, 4]
o = {m: RS.simulate_outage(m) for m in ("nada", "retry", "breaker")}
assert o["breaker"]["chamadas_durante_a_queda"] < o["nada"]["chamadas_durante_a_queda"] / 10 < o["retry"]["chamadas_durante_a_queda"]
assert RS.retry_storm("recuo")["requisicoes_totais"] < RS.retry_storm("fixo")["requisicoes_totais"]
srv, host = RS.serve_slow(0.3)
t0 = time.perf_counter(); assert RS.call_with_timeout(host, 0.05) is False; assert time.perf_counter() - t0 < 0.2
assert RS.call_with_timeout(host, 3) is True
srv.shutdown()

# ===== idempotência
api = I.PaymentAPI()
s1, r1 = api.charge({"cliente": "a", "valor": 5}, "k1")
s2, r2 = api.charge({"cliente": "a", "valor": 5}, "k1")
assert s1 == s2 == 200 and r1 == r2 and len(api.charges) == 1 and api.replays == 1      # devolve a resposta ORIGINAL
assert api.charge({"cliente": "a", "valor": 6}, "k1")[0] == 422                          # mesma chave, outro corpo
api = I.PaymentAPI(work_s=0.05)
res = []
ts = [threading.Thread(target=lambda: res.append(api.charge({"cliente": "z", "valor": 1}, "kk")[0])) for _ in range(16)]
[t.start() for t in ts]; [t.join() for t in ts]
assert len(api.charges) == 1 and sorted(res).count(200) >= 1 and set(res) <= {200, 409}  # 16 chamadas simultâneas, uma cobrança
clk = {"t": 0.0}
api = I.PaymentAPI(ttl_s=10, clock=lambda: clk["t"])
api.charge({"cliente": "a", "valor": 1}, "k"); clk["t"] = 11
api.charge({"cliente": "a", "valor": 1}, "k")
assert len(api.charges) == 2                                                             # depois do prazo, a chave expirou
n0 = I.run_clients(I.PaymentAPI(use_keys=False), 300, 0.1, 0.2, 4, False)
n1 = I.run_clients(I.PaymentAPI(), 300, 0.1, 0.2, 4, True)
assert n0["cobrancas_duplicadas"] > 0 and n1["cobrancas_duplicadas"] == 0

# ===== sobrecarga
import sobrecarga as SO
a = SO.run(400, 1.0, 4, 0.01, None, 0.3)
b = SO.run(400, 1.0, 4, 0.01, 8, 0.3)
assert a["rejeitadas"] == 0 and b["p99_ms"] < 150
print("OK")
