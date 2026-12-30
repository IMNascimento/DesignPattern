import os, tempfile, sqlite3, time
import escritas as E
import arquivos as A

# ---- lote: mesmos dados, menos commits
tmp = tempfile.mkdtemp()
rows = [(i, "click") for i in range(500)]
for b in (1, 100):
    db = E.open_events_db(os.path.join(tmp, f"e{b}.db"))
    E.insert_in_batches(db, rows, b)
    assert db.execute("select count(*) from events").fetchone()[0] == 500

# ---- sharding: chave quente desequilibra; sal espalha
keys = E.skewed_keys(1000, 50000)
uniform = [f"user{i % 1000}" for i in range(50000)]
assert E.imbalance(E.shard_loads(uniform, 8)) < 1.15
heavy = E.imbalance(E.shard_loads(keys, 8))
hot = {k for k, _ in __import__("collections").Counter(keys).most_common(3)}
salted = E.imbalance(E.shard_loads(keys, 8, salt=8, hot=hot))
assert heavy > 1.5 and salted < heavy, (heavy, salted)

# ---- fila: sem limite cresce; com limite o produtor é freado
unb = E.run_producer_consumer(0, 400, 200, 0.6)
bnd = E.run_producer_consumer(20, 400, 200, 0.6)
assert unb["max_depth"] > 40 and bnd["max_depth"] <= 20
assert bnd["produced"] < unb["produced"]

# ---- agregação local: mesmo resultado, muito menos gravações
ks = [f"k{i % 50}" for i in range(5000)]
d1 = sqlite3.connect(":memory:", isolation_level=None); d1.execute("create table counters (k text primary key, n integer)")
d2 = sqlite3.connect(":memory:", isolation_level=None); d2.execute("create table counters (k text primary key, n integer)")
E.count_per_event(d1, ks)
w = E.count_aggregated(d2, ks, 1000)
assert sorted(d1.execute("select * from counters")) == sorted(d2.execute("select * from counters"))
assert w == 5 * 50

# ---- URL assinada
sec = b"segredo"
u = A.sign_url("/files/a.mp4", 1000, sec)
assert A.verify_url(u, sec, now=999) and A.verify_url(u, sec, now=1000)
assert not A.verify_url(u, sec, now=1001)                          # expirada
assert not A.verify_url(u.replace("a.mp4", "b.mp4"), sec, now=999) # caminho trocado
assert not A.verify_url(u, b"outro", now=999) and not A.verify_url("lixo", sec, now=0)

# ---- upload: streaming e memória dão o mesmo hash; a memória é que muda (medida em medir.py)
for mode in ("memoria", "streaming"):
    srv, host, res = A.serve_upload(mode)
    exp = A.post_stream(host, 5 * (1 << 20))
    assert res["sha256"] == exp and res["bytes"] == 5 * (1 << 20)
    srv.shutdown()

# ---- upload retomável: menos bytes reenviados
import hashlib
data = os.urandom(1 << 20)
store = {}
sent_whole = A.upload_whole(data, fail_at_byte=int(len(data) * 0.9), store=store)
cs = A.ChunkStore()
sent_res = A.upload_resumable(data, 1 << 16, int(len(data) * 0.9), cs)
assert store["data"] == data and cs.assemble(16) == data
assert sent_whole == int(len(data) * 0.9) + len(data)
assert sent_res < len(data) * 1.1 and sent_res < sent_whole
try:
    cs.put(0, b"x", "00"); raise SystemExit("deveria rejeitar")
except ValueError:
    pass
print("OK")
