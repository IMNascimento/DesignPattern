"""Medições do artigo 5. Rode: python3 medir.py  (gera resultados.json)"""
import functools, json, math, platform, timeit

import usuarios as u


def ns(fn, number, rounds=9):
    return min(timeit.timeit(fn, number=number) / number * 1e9 for _ in range(rounds))


def slope(xs, ys):
    lx, ly = [math.log(x) for x in xs], [math.log(y) for y in ys]
    mx, my = sum(lx) / len(lx), sum(ly) / len(ly)
    return sum((a - mx) * (b - my) for a, b in zip(lx, ly)) / sum((a - mx) ** 2 for a in lx)


def layers():
    def base(x):
        return x

    out = {"camadas": [0, 1, 2, 4, 8], "funcao_args_kwargs_ns": [], "funcao_explicita_ns": [], "objeto_ns": []}
    for k in out["camadas"]:
        fa = fe = base
        for _ in range(k):
            fa, fe = u.passthrough(fa), u.passthrough_explicit(fe)
        repo = type("R", (), {"get": lambda self, i: i})()
        for _ in range(k):
            repo = _Pass(repo)
        out["funcao_args_kwargs_ns"].append(ns(lambda: fa(1), 300_000))
        out["funcao_explicita_ns"].append(ns(lambda: fe(1), 300_000))
        out["objeto_ns"].append(ns(lambda: repo.get(1), 300_000))
    for key in ("funcao_args_kwargs", "funcao_explicita", "objeto"):
        v = out[key + "_ns"]
        out["ns_por_camada_" + key] = (v[-1] - v[0]) / out["camadas"][-1]
    return out


class _Pass:
    def __init__(self, inner):
        self.inner = inner

    def get(self, i):
        return self.inner.get(i)


def cache():
    slow = lambda x: u.work(3000)
    t_work = ns(lambda: u.work(3000), 20_000)
    manual, lru = u.cached(slow), functools.lru_cache(maxsize=None)(slow)
    manual(1); lru(1)
    out = {"custo_trabalho_ns": t_work,
           "acerto_ns": {"direto": ns(lambda: slow(1), 20_000), "dict_manual": ns(lambda: manual(1), 500_000), "lru_cache": ns(lambda: lru(1), 500_000)},
           "taxa_de_acerto": []}
    n = 2000
    for hit in (0.0, 0.5, 0.9, 0.99):
        uniq = max(1, int(round(n * (1 - hit))))
        keys = [i % uniq for i in range(n)]

        def run(wrapper_factory):
            f = wrapper_factory()
            for k in keys:
                f(k)

        t_none = min(timeit.timeit(lambda: [slow(k) for k in keys], number=1) for _ in range(5)) / n * 1e9
        t_man = min(timeit.timeit(lambda: run(lambda: u.cached(slow)), number=1) for _ in range(5)) / n * 1e9
        t_lru = min(timeit.timeit(lambda: run(lambda: functools.lru_cache(maxsize=None)(slow)), number=1) for _ in range(5)) / n * 1e9
        out["taxa_de_acerto"].append({"acerto": hit, "sem_cache_ns": t_none, "dict_manual_ns": t_man, "lru_cache_ns": t_lru})
    return out


def proxy():
    size = 200_000
    eager = min(timeit.timeit(lambda: u.BigIndex(size), number=1) for _ in range(5)) * 1000
    create_proxy = ns(lambda: u.LazyProxy(lambda: u.BigIndex(size)), 100_000)

    def first_access():
        p = u.LazyProxy(lambda: u.BigIndex(size))
        p.lookup(5)

    first = min(timeit.timeit(first_access, number=1) for _ in range(5)) * 1000
    real = u.BigIndex(size)
    p = u.LazyProxy(lambda: real)
    p.lookup(5)
    ps = u.LazyProxyWithClass(lambda: real)
    ps.lookup(5)
    return {"criar_real_ms": eager, "criar_proxy_ns": create_proxy, "primeiro_acesso_ms": first,
            "acesso_ns": {"direto": ns(lambda: real.lookup(5), 500_000), "via_proxy": ns(lambda: p.lookup(5), 500_000),
                          "via_proxy_com_class": ns(lambda: ps.lookup(5), 500_000)}}


if __name__ == "__main__":
    r = {"python": platform.python_version(), "so": platform.platform(),
         "camadas": layers(), "cache": cache(), "proxy": proxy()}
    json.dump(r, open("resultados.json", "w"), indent=2, ensure_ascii=False)
    print(json.dumps(r, indent=2, ensure_ascii=False))
