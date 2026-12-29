"""Medições do artigo 3. Rode: python3 medir.py  (gera resultados.json)"""
import functools, json, platform, timeit

import pedidos as p


def ns(fn, number, rounds=9):
    return min(timeit.timeit(fn, number=number) / number * 1e9 for _ in range(rounds))


def strategy():
    co = p.Checkout(p.ExpressShipping())
    expr = p.SHIPPING_FUNCS["express"]
    part = functools.partial(p.standard, 2.0)
    out = {
        "funcao_direta": ns(lambda: p.express(2.0, 100.0), 500_000),
        "objeto_estrategia": ns(lambda: co.total(100.0, 2.0, 100.0), 500_000),
        "dict_de_funcoes": ns(lambda: p.SHIPPING_FUNCS["carrier4"](2.0, 100.0), 500_000),
        "if_primeiro_ramo": ns(lambda: p.shipping_if_chain("pickup", 2.0, 100.0), 500_000),
        "if_ultimo_ramo": ns(lambda: p.shipping_if_chain("carrier4", 2.0, 100.0), 500_000),
    }
    return out


def state():
    def run_state():
        o = p.Order(); o.pay(); o.ship(); o.deliver()

    def run_table():
        o = p.TableOrder(); o.apply("pay"); o.apply("ship"); o.apply("deliver")

    def run_flag():
        o = p.FlagOrder(); o.apply("pay"); o.apply("ship"); o.apply("deliver")

    def bad_state():
        o = p.Order()
        try:
            o.ship()
        except p.IllegalTransition:
            pass

    def bad_table():
        o = p.TableOrder()
        try:
            o.apply("ship")
        except p.IllegalTransition:
            pass

    def bad_flag():
        o = p.FlagOrder()
        try:
            o.apply("ship")
        except p.IllegalTransition:
            pass

    return {
        "caminho_feliz_ns": {"classes_state": ns(run_state, 100_000), "tabela": ns(run_table, 100_000), "if_elif": ns(run_flag, 100_000)},
        "transicao_ilegal_ns": {"classes_state": ns(bad_state, 100_000), "tabela": ns(bad_table, 100_000), "if_elif": ns(bad_flag, 100_000)},
    }


def template():
    raw0, raw100 = p.make_csv(0), p.make_csv(100)
    store = p.MemoryStore()
    imp = p.CsvImporter(store)

    def tm(raw):
        store.items.clear()
        return imp.run(raw)

    def fn(raw):
        store.items.clear()
        return p.run_import(imp.parse, p.default_validate, p.default_transform, store.items.extend, raw)

    return {
        "vazio_ns": {"template_method": ns(lambda: tm(raw0), 50_000), "funcoes": ns(lambda: fn(raw0), 50_000)},
        "cem_linhas_us": {"template_method": ns(lambda: tm(raw100), 2_000) / 1000, "funcoes": ns(lambda: fn(raw100), 2_000) / 1000},
    }


if __name__ == "__main__":
    r = {"python": platform.python_version(), "so": platform.platform(),
         "strategy_ns": strategy(), "state": state(), "template": template()}
    json.dump(r, open("resultados.json", "w"), indent=2, ensure_ascii=False)
    print(json.dumps(r, indent=2, ensure_ascii=False))
