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
print("OK")
