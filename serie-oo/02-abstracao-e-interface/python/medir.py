"""Medições do artigo 2 (OO). Rode: python3 medir.py  (gera resultados.json)"""
import json, platform, timeit

import pagamentos as p


def ns(fn, number, rounds=9):
    return min(timeit.timeit(fn, number=number) / number * 1e9 for _ in range(rounds))


def chamadas():
    fake, st = p.FakeGateway(), p.StructuralGateway()
    fake.charges = None  # evita crescer a lista na medição
    class Plain:
        def charge(self, a, t): return "r"
    class ABCImpl(p.GatewayABC):
        def charge(self, a, t): return "r"
    plain, abc_impl = Plain(), ABCImpl()
    fn = lambda a, t: "r"
    out = {
        "funcao_direta": ns(lambda: fn(1, "t"), 1_000_000),
        "metodo_classe_comum": ns(lambda: plain.charge(1, "t"), 1_000_000),
        "metodo_via_abc": ns(lambda: abc_impl.charge(1, "t"), 1_000_000),
        "metodo_estrutural": ns(lambda: st.charge(1, "t"), 1_000_000),
    }
    for k in (1, 3, 5, 10):
        s = p.stack(plain, k)
        out[f"camadas_{k}"] = ns(lambda: s.charge(1, "t"), 500_000)
    return out


def checagens():
    abc_ok, st = p.FakeGateway(), p.StructuralGateway()
    class Plain:
        def charge(self, a, t): return "r"
    pl = Plain()
    isinstance(st, p.GatewayRuntime)  # aquece o cache do ABC/Protocol
    return {
        "isinstance_classe_comum": ns(lambda: isinstance(pl, Plain), 1_000_000),
        "isinstance_abc_nominal": ns(lambda: isinstance(abc_ok, p.GatewayABC), 1_000_000),
        "isinstance_protocol_runtime": ns(lambda: isinstance(st, p.GatewayRuntime), 200_000),
        "hasattr": ns(lambda: hasattr(st, "charge"), 1_000_000),
    }


def repositorio(n=1000):
    mem, sql = p.MemoryRepo(), p.SqliteRepo()
    for i in range(5000):
        mem.add(f"o{i}", i)
        sql.add(f"o{i}", i)
    ids = [f"o{i}" for i in range(n)]
    return {
        "n": n,
        "memoria_um_a_um_us": ns(lambda: p.totals_one_by_one(mem, ids), 200, 5) / 1000,
        "memoria_get_many_us": ns(lambda: mem.get_many(ids), 200, 5) / 1000,
        "sqlite_um_a_um_us": ns(lambda: p.totals_one_by_one(sql, ids), 20, 5) / 1000,
        "sqlite_get_many_us": ns(lambda: sql.get_many(ids), 50, 5) / 1000,
    }


R = {"ambiente": {"python": platform.python_version(), "so": platform.platform()},
     "chamada_ns": chamadas(), "checagem_ns": checagens(), "repositorio": repositorio()}
json.dump(R, open("resultados.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(R, indent=1, ensure_ascii=False))
