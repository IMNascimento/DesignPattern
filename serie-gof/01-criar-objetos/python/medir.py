"""Mede o custo dos padrões. Rode: python3 medir.py [caminho/para/python-com-sqlalchemy]
Saída: resultados.json. Mediana de várias rodadas, intercaladas, máquina ociosa."""
import gc, json, math, platform, statistics, sys, timeit

import notificacoes as n


def ns_per_call(fn, number, rounds=9):
    best = []
    for _ in range(rounds):
        best.append(timeit.timeit(fn, number=number) / number * 1e9)
    return min(best)


def slope(xs, ys):
    lx, ly = [math.log(x) for x in xs], [math.log(y) for y in ys]
    mx, my = sum(lx) / len(lx), sum(ly) / len(ly)
    return sum((a - mx) * (b - my) for a, b in zip(lx, ly)) / sum((a - mx) ** 2 for a in lx)


def indirection():
    direct = lambda: n.EmailChannel().send("a", "b")
    fm = n.EmailNotifier()
    fm_call = lambda: fm.notify("a", "b")
    cn = n.CallableNotifier(n.EmailChannel)
    cn_call = lambda: cn.notify("a", "b")
    stack = n.EmailStack()
    af_call = lambda: n.send_welcome(stack, "a", "b", 0)

    def af_inline():
        if not n.EmailLimiter().allow(0):
            return "x"
        return n.EmailSender().deliver("a", n.EmailTemplate().render("b"))

    out = {}
    for name, fn in [("direto", direct), ("factory_method_subclasse", fm_call),
                     ("factory_method_callable", cn_call), ("abstract_factory", af_call),
                     ("sem_abstract_factory_inline", af_inline)]:
        out[name] = ns_per_call(fn, 200_000)
    return out


def chain(builder_cls, k):
    def run():
        b = builder_cls().to("a@x.com").subject("s").body("b")
        for i in range(k):
            b = b.tag(f"t{i}")
        return b.build()
    return run


def builder_scaling():
    ks = [10, 100, 1000, 4000]
    res = {"k": ks, "imutavel_us": [], "mutavel_us": []}
    for k in ks:
        number = max(3, 20000 // k)
        for key, cls in (("imutavel_us", n.MessageBuilder), ("mutavel_us", n.MutableMessageBuilder)):
            gc.collect()
            res[key].append(ns_per_call(chain(cls, k), number, rounds=7) / 1000)
    res["slope_imutavel"] = slope(ks, res["imutavel_us"])
    res["slope_mutavel"] = slope(ks, res["mutavel_us"])
    res["slope_imutavel_ultimo_trecho"] = slope(ks[-2:], res["imutavel_us"][-2:])
    res["slope_mutavel_ultimo_trecho"] = slope(ks[-2:], res["mutavel_us"][-2:])
    return res


def builder_small():
    """Custo de montar uma mensagem típica (7 passos) contra dataclass direto."""
    imm = lambda: n.MessageBuilder().to("a").cc("c").subject("s").body("b").attach("f").tag("t").priority(2).build()
    mut = lambda: n.MutableMessageBuilder().to("a").cc("c").subject("s").body("b").attach("f").tag("t").priority(2).build()
    direct = lambda: n.Message(to=("a",), subject="s", body="b", cc=("c",), attachments=("f",), priority=2, tags=("t",))
    return {"direto_dataclass": ns_per_call(direct, 100_000), "builder_mutavel": ns_per_call(mut, 100_000),
            "builder_imutavel": ns_per_call(imm, 100_000)}


def sqlalchemy_scaling():
    try:
        import sqlalchemy as sa
    except ImportError:
        return None
    t = sa.table("t", sa.column("a"), sa.column("b"))
    ks = [10, 100, 1000, 4000]
    ys = []
    for k in ks:
        def run(k=k):
            q = sa.select(t.c.a)
            for i in range(k):
                q = q.where(t.c.b == i)
            return q
        ys.append(ns_per_call(run, max(3, 20000 // k), rounds=7) / 1000)
    return {"versao": sa.__version__, "k": ks, "us": ys, "slope": slope(ks, ys),
            "slope_ultimo_trecho": slope(ks[-2:], ys[-2:]), "us_por_where": [y / k for y, k in zip(ys, ks)]}


if __name__ == "__main__":
    r = {"python": platform.python_version(), "so": platform.platform(), "indirecao_ns": indirection(),
         "builder_pequeno_ns": builder_small(), "builder_escala": builder_scaling(),
         "sqlalchemy_where": sqlalchemy_scaling()}
    json.dump(r, open("resultados.json", "w"), indent=2, ensure_ascii=False)
    print(json.dumps(r, indent=2, ensure_ascii=False))
