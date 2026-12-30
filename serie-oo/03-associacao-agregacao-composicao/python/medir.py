"""Medições do artigo 3 (OO). Rode: python3 medir.py  (gera resultados.json)"""
import gc, json, platform, time, timeit, tracemalloc

import pedidos as p


def ns(fn, number, rounds=9):
    return min(timeit.timeit(fn, number=number) / number * 1e9 for _ in range(rounds))


def ciclo(cls, n=50_000, itens=3):
    """Cria n pedidos com `itens` itens, solta todos e mede a memória antes e depois do coletor."""
    gc.collect()
    gc.disable()
    tracemalloc.start()
    base = tracemalloc.get_traced_memory()[0]
    t0 = time.perf_counter()
    orders = []
    for _ in range(n):
        o = cls()
        for k in range(itens):
            o.add(f"sku{k}")
        orders.append(o)
    cria_ms = (time.perf_counter() - t0) * 1000
    vivo = tracemalloc.get_traced_memory()[0] - base
    orders = None
    depois_del = tracemalloc.get_traced_memory()[0] - base
    t0 = time.perf_counter()
    coletados = gc.collect()
    gc_ms = (time.perf_counter() - t0) * 1000
    depois_gc = tracemalloc.get_traced_memory()[0] - base
    tracemalloc.stop()
    gc.enable()
    return {
        "n_pedidos": n, "itens_por_pedido": itens,
        "criar_ms": cria_ms,
        "memoria_viva_mb": vivo / 1e6,
        "memoria_apos_del_sem_gc_mb": depois_del / 1e6,
        "gc_collect_ms": gc_ms,
        "objetos_que_o_gc_coletou": coletados,
        "memoria_apos_gc_mb": depois_gc / 1e6,
    }


def acesso():
    s, w = p.StrongOrder(), p.WeakOrder()
    si, wi = s.add("a"), w.add("a")
    return {
        "pai_referencia_forte": ns(lambda: si.order, 2_000_000),
        "pai_weakref": ns(lambda: wi.order, 2_000_000),
    }


def criar_um():
    return {
        "pedido_com_3_itens_forte": ns(lambda: (lambda o: [o.add("a"), o.add("b"), o.add("c")])(p.StrongOrder()), 100_000),
        "pedido_com_3_itens_fraco": ns(lambda: (lambda o: [o.add("a"), o.add("b"), o.add("c")])(p.WeakOrder()), 100_000),
    }


R = {"ambiente": {"python": platform.python_version(), "so": platform.platform()},
     "ciclo_forte": ciclo(p.StrongOrder), "ciclo_fraco": ciclo(p.WeakOrder),
     "acesso_ns": acesso(), "criar_ns": criar_um()}
json.dump(R, open("resultados.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(R, indent=1, ensure_ascii=False))
