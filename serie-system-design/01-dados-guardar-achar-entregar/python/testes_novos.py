import os, sqlite3, tempfile, threading, uuid
import bloom as B
import ids as I
import paginacao as P
import particao as Pa

# ---- consistent hashing
keys = [f"k{i}" for i in range(20000)]
nodes = [f"n{i}" for i in range(8)]
ring8 = Pa.HashRing(nodes, 200)
assert Pa.HashRing(nodes, 200).get("abc") == ring8.get("abc")             # determinístico
ring9 = Pa.HashRing(nodes + ["n8"], 200)
moved_ring = Pa.fraction_moved(keys, ring8.get, ring9.get)
moved_mod = Pa.fraction_moved(keys, lambda k: Pa.mod_node(k, 8), lambda k: Pa.mod_node(k, 9))
assert moved_mod > 0.8 and moved_ring < 0.2, (moved_mod, moved_ring)
# as chaves que mudam no anel vão todas para o nó novo
assert all(ring9.get(k) == "n8" for k in keys if ring8.get(k) != ring9.get(k))
# remover o nó devolve o roteamento original
ring9.remove("n8")
assert all(ring9.get(k) == ring8.get(k) for k in keys)
# nós virtuais equilibram
few = Pa.imbalance(Pa.loads(keys, Pa.HashRing(nodes, 1).get), 8)
many = Pa.imbalance(Pa.loads(keys, Pa.HashRing(nodes, 200).get), 8)
assert many < few and many < 1.3, (few, many)

# ---- Bloom
bf = B.BloomFilter(5000, 10)
present = [f"p{i}" for i in range(5000)]
for k in present:
    bf.add(k)
assert all(k in bf for k in present)                                      # nunca há falso negativo
fp = sum(f"a{i}" in bf for i in range(20000)) / 20000
th = B.theoretical_fpr(5000, bf.m, bf.k)
assert 0.2 * th < fp < 3 * th and fp < 0.03, (fp, th)
assert B.BloomFilter(10, 8).size_bytes == 10

# ---- paginação
tmp = tempfile.mkdtemp()
db = P.make_items_db(os.path.join(tmp, "i.db"), 5000)
assert P.page_offset(db, 100, 5) == P.page_keyset(db, 100, 5) == [101, 102, 103, 104, 105]
# com empates em score, o cursor (score, id) devolve o mesmo que o offset, sem repetir nem perder
a = P.page_offset_score(db, 1234, 50)
b = P.page_keyset_score(db, P.page_offset_score(db, 1233, 1)[0], 50)
assert a == b
# inserções entre as páginas: offset repete, cursor não
exp = set(range(1, 1001))
s_off = P.read_feed(P.feed_db(1000), 100, P.insert_new(5), use_cursor=False)
s_cur = P.read_feed(P.feed_db(1000), 100, P.insert_new(5), use_cursor=True)
d_off, m_off = P.duplicates_and_missing(s_off, exp)
d_cur, m_cur = P.duplicates_and_missing(s_cur, exp)
assert d_off > 0 and m_off == 0 and d_cur == 0 and m_cur == 0, (d_off, m_off, d_cur, m_cur)
# remoções de itens já vistos entre as páginas: offset perde, cursor não
s_off = P.read_feed(P.feed_db(1000), 100, P.delete_newest(3), use_cursor=False)
s_cur = P.read_feed(P.feed_db(1000), 100, P.delete_newest(3), use_cursor=True)
assert len(set(s_off)) < len(set(s_cur)), (len(set(s_off)), len(set(s_cur)))

# ---- IDs: snowflake
sf = I.Snowflake(3)
a, b = sf.next(), sf.next()
assert b > a and I.snowflake_parts(a)[1] == 3
out: list[list[int]] = []
def work():
    mine = [sf.next() for _ in range(20000)]
    out.append(mine)
ts = [threading.Thread(target=work) for _ in range(8)]
[t.start() for t in ts]; [t.join() for t in ts]
allids = [x for l in out for x in l]
assert len(set(allids)) == len(allids) == 160000                      # únicos entre threads
assert all(l == sorted(l) and len(set(l)) == len(l) for l in out)     # crescentes dentro de cada thread
# sequência estoura dentro de um milissegundo: espera o próximo
t = [1000]
def clk():
    t[0] += 0 if clk.calls % 5000 else 1
    clk.calls += 1
    return t[0]
clk.calls = 1
sf2 = I.Snowflake(1, clock_ms=clk)
got = [sf2.next() for _ in range(9000)]
assert len(set(got)) == 9000 and got == sorted(got)
# relógio volta: espera, não repete
clock = [5000]
slept = []
def back_sleep(s):
    slept.append(s); clock[0] += 3
sf3 = I.Snowflake(1, clock_ms=lambda: clock[0], sleep=back_sleep)
x = sf3.next(); clock[0] = 4997; y = sf3.next()
assert y > x and slept
try:
    I.Snowflake(5000)
    raise SystemExit("deveria rejeitar")
except ValueError:
    pass

# ---- UUIDv7
u = I.uuid7(1_700_000_000_000)
assert u.version == 7 and u.variant == uuid.RFC_4122
assert (u.int >> 80) == 1_700_000_000_000
assert I.uuid7(1000).bytes < I.uuid7(2000).bytes < I.uuid7(3000).bytes
assert len({I.uuid7(5) for _ in range(1000)}) == 1000
print("OK")
