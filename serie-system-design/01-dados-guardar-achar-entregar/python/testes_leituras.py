import os, tempfile, threading, time
import sqlite3
import leituras as L

tmp = tempfile.mkdtemp()
for idx, esperado in ((False, "SCAN"), (True, "SEARCH")):
    path = os.path.join(tmp, f"u{idx}.db")
    L.make_urls_db(path, 2000, idx)
    c = sqlite3.connect(path)
    assert esperado in L.query_plan(c, "c0000100"), L.query_plan(c, "c0000100")
    assert L.lookup(c, "c0000100") == "https://example.com/100" and L.lookup(c, "nao-existe") is None

# LRU e estatísticas
cache = L.CacheAside(2)
load = lambda k: k.upper()
cache.get("a", load); cache.get("b", load); cache.get("a", load); cache.get("c", load)   # b sai
assert (cache.hits, cache.misses) == (1, 3)
cache.get("b", load)
assert cache.misses == 4

# stampede: 40 threads, mesma chave ausente, carga lenta
def stampede(cache_cls):
    loads = []
    def loader(k):
        loads.append(k); time.sleep(0.03); return "v"
    c = cache_cls()
    ts = [threading.Thread(target=lambda: c.get("k", loader)) for _ in range(40)]
    [t.start() for t in ts]; [t.join() for t in ts]
    return len(loads)
assert stampede(L.NaiveCache) > 10
assert stampede(L.SingleFlightCache) == 1

# réplica: lê o que acabou de escrever só com o roteamento sticky
s = L.ReplicatedStore(lag_s=0.05)
s.write("k", "novo")
assert s.read_replica("k") is None and s.read_primary("k") == "novo"          # leitura velha na réplica
time.sleep(0.08)
assert s.read_replica("k") == "novo"                                           # depois do atraso, convergiu
s2 = L.ReplicatedStore(lag_s=0.05)
r = L.StickyReader(s2, window_s=0.2)
r.write("ana", "k", "v")
assert r.read("ana", "k") == "v"                                               # ana lê o que escreveu
assert r.read("bia", "k") is None                                              # bia ainda pode ver o velho
print("OK")
