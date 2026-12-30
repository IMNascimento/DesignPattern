import configurar
configurar.configurar()
cid = configurar.popular(n_orders=10)

from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

c = Client()
bodies, queries = {}, {}
for name in ("a", "a2", "b", "c"):
    with CaptureQueriesContext(connection) as q:
        r = c.get(f"/{name}/{cid}/")
    assert r.status_code == 200
    bodies[name] = r.content.decode()
    queries[name] = len(q)

# as quatro versões produzem a mesma página
assert len(set(bodies.values())) == 1, bodies
assert "<li>#0: 1400</li>" in bodies["a"]      # 1*100 + 2*200 + 3*300 = 1400
# o N+1 aparece na contagem de consultas
assert queries == {"a": 1 + 1 + 10, "a2": 3, "b": 3, "c": 2}, queries
print("OK", queries)
