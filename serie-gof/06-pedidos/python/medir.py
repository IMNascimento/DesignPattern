"""Medições do artigo 6. Rode: python3 medir.py  (gera resultados.json)"""
import gc, json, math, platform, timeit, tracemalloc

import pedidos as p


def ns(fn, number, rounds=9):
    return min(timeit.timeit(fn, number=number) / number * 1e9 for _ in range(rounds))


def slope(xs, ys):
    lx, ly = [math.log(x) for x in xs], [math.log(y) for y in ys]
    mx, my = sum(lx) / len(lx), sum(ly) / len(ly)
    return sum((a - mx) * (b - my) for a, b in zip(lx, ly)) / sum((a - mx) ** 2 for a in lx)


class _Pass(p.Handler):
    def check(self, req):
        return None


class _Reject(p.Handler):
    def check(self, req):
        return p.Response(401, "x")


def chains():
    lengths = [1, 2, 4, 8, 16]
    out = {"tamanho": lengths, "classica_ns": [], "middleware_ns": [], "plana_ns": [], "rejeita_no_primeiro_ns": {}}
    r = p.Request("1.1.1.1", "ana", "oi")
    for k in lengths:
        head = _Pass()
        cur = head
        for _ in range(k - 1):
            cur = cur.then(_Pass())
        mw = p.build_middleware([(lambda nxt: (lambda req: nxt(req))) for _ in range(k)], p.final_view)
        checks = [lambda req: None for _ in range(k)]
        out["classica_ns"].append(ns(lambda: head.handle(r), 100_000))
        out["middleware_ns"].append(ns(lambda: mw(r), 100_000))
        out["plana_ns"].append(ns(lambda: p.run_flat(checks, r), 100_000))
    # rejeição cedo: 16 tratadores, o primeiro rejeita, contra o último rejeitando
    first = _Reject(); cur = first
    for _ in range(15):
        cur = cur.then(_Pass())
    head2 = _Pass(); cur = head2
    for _ in range(14):
        cur = cur.then(_Pass())
    cur.then(_Reject())
    out["rejeita_no_primeiro_ns"] = {"primeiro": ns(lambda: first.handle(r), 100_000), "ultimo": ns(lambda: head2.handle(r), 100_000)}
    out["ns_por_tratador_classica"] = (out["classica_ns"][-1] - out["classica_ns"][0]) / (lengths[-1] - 1)
    out["ns_por_tratador_middleware"] = (out["middleware_ns"][-1] - out["middleware_ns"][0]) / (lengths[-1] - 1)
    out["ns_por_tratador_plana"] = (out["plana_ns"][-1] - out["plana_ns"][0]) / (lengths[-1] - 1)
    return out


def make_doc(n_lines):
    return p.Document([f"linha {i} " + "x" * 40 for i in range(n_lines)])


def undo_scaling():
    """Custo de uma edição com desfazer: comando contra cápsula, em função do tamanho do documento."""
    sizes = [1_000, 10_000, 100_000]
    out = {"linhas": sizes, "comando_us": [], "memento_us": []}
    for n in sizes:
        doc = make_doc(n)
        h = p.CommandHistory(doc)

        def with_cmd():
            h.execute(p.ReplaceLine(n // 2, "novo"))
            h._done.clear()

        doc2 = make_doc(n)
        h2 = p.SnapshotHistory(doc2)

        def with_snap():
            h2.execute(lambda d: d.lines.__setitem__(n // 2, "novo"))
            h2._done.clear()

        number = max(50, 200_000 // n)
        out["comando_us"].append(ns(with_cmd, number, 7) / 1000)
        out["memento_us"].append(ns(with_snap, number, 7) / 1000)
    out["expoente_comando"] = slope(sizes, out["comando_us"])
    out["expoente_memento"] = slope(sizes, out["memento_us"])
    return out


def undo_memory(n_lines=10_000, edits=1_000):
    res = {"linhas": n_lines, "edicoes": edits}
    for name in ("comando", "memento"):
        gc.collect()
        doc = make_doc(n_lines)
        tracemalloc.start()
        if name == "comando":
            h = p.CommandHistory(doc)
            for i in range(edits):
                h.execute(p.ReplaceLine(i % n_lines, f"editada {i}"))
        else:
            h = p.SnapshotHistory(doc)
            for i in range(edits):
                h.execute(lambda d, i=i: d.lines.__setitem__(i % n_lines, f"editada {i}"))
        cur, _ = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        res[f"{name}_MB"] = cur / 1e6
        t0 = timeit.default_timer()
        while h.undo():
            pass
        res[f"{name}_desfazer_tudo_ms"] = (timeit.default_timer() - t0) * 1000
        del h, doc
    return res


if __name__ == "__main__":
    r = {"python": platform.python_version(), "so": platform.platform(),
         "cadeia": chains(), "desfazer_tempo": undo_scaling(), "desfazer_memoria": undo_memory()}
    json.dump(r, open("resultados.json", "w"), indent=2, ensure_ascii=False)
    print(json.dumps(r, indent=2, ensure_ascii=False))
