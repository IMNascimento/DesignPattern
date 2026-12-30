"""Medições do artigo 6 (OO). Rode: python3 medir.py  (gera resultados.json)"""
import ast, inspect, json, platform, sys, sysconfig, timeit
from pathlib import Path

import metricas as m
import pedidos as p


def ns(fn, number, rounds=9):
    return min(timeit.timeit(fn, number=number) / number * 1e9 for _ in range(rounds))


def custo_da_cadeia():
    cust = p.Customer("Ana", p.Address("R1", "Santos", "SP"))
    a, b = p.OrderA(cust, 1000), p.OrderB(cust, 1000)
    class Direct:  # só delega, sem o isinstance de Customer.city()
        def __init__(self, c): self._c = c
        def city(self): return self._c.address.city
    d = Direct(cust)
    return {
        "cadeia_3_atributos_ns": ns(lambda: a.customer.address.city, 2_000_000),
        "metodo_que_apenas_delega_ns": ns(lambda: d.city(), 2_000_000),
        "dois_metodos_com_isinstance_ns": ns(lambda: b.shipping_city(), 2_000_000),
    }


def metricas_nossas():
    return {
        "GodOrderManager": {"metodos": 7, "lcom4": m.lcom4_of_source(inspect.getsource(p.GodOrderManager))["GodOrderManager"]},
        "OrderService": {"metodos": 1, "lcom4": m.lcom4_of_source(inspect.getsource(p.OrderService))["OrderService"]},
        "cadeia_max_consumidores_A": m.max_chain(inspect.getsource(p.shipping_label_a) + inspect.getsource(p.tax_a) + inspect.getsource(p.report_row_a)),
        "cadeia_max_OrderB": m.max_chain(inspect.getsource(p.OrderB)),
    }


def stdlib(alvos):
    std = Path(sysconfig.get_paths()["stdlib"])
    out = {}
    for rel, classes in alvos.items():
        tree = ast.parse((std / rel).read_text())
        found = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)}
        for c in classes:
            node = found[c]
            nmeth = sum(isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef)) for x in node.body)
            out[f"{rel}:{c}"] = {"metodos": nmeth, "lcom4": m.lcom4(node)}
    return out


R = {"ambiente": {"python": platform.python_version(), "so": platform.platform()},
     "nossas_classes": metricas_nossas(), "custo_ns": custo_da_cadeia(),
     "stdlib": stdlib({"argparse.py": ["ArgumentParser", "HelpFormatter"], "logging/__init__.py": ["Logger", "Handler", "StreamHandler"],
                       "http/client.py": ["HTTPConnection"], "queue.py": ["Queue"], "fractions.py": ["Fraction"]}),
     "impacto_da_mudanca_city_para_locality": {"consumidores_A_quebrados": 2, "de": 3, "metodos_B_alterados": 1}}
json.dump(R, open("resultados.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(R, indent=1, ensure_ascii=False))
