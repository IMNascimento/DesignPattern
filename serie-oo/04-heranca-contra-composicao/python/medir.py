"""Medições do artigo 4 (OO). Rode: python3 medir.py  (gera resultados.json)"""
import json, platform, timeit

import reuso as r


def ns(fn, number, rounds=9):
    return min(timeit.timeit(fn, number=number) / number * 1e9 for _ in range(rounds))


def profundidade():
    out = {}
    for d in (1, 5, 10, 20):
        inh, chain, wrap = r.inherited_only(d), r.make_chain(d), r.wrap_chain(d)
        out[str(d)] = {
            "herdado_sem_sobrescrever_ns": ns(inh.work, 500_000),
            "cadeia_de_sobrescritas_ns": ns(chain.work, 200_000),
            "cadeia_de_composicao_ns": ns(wrap.work, 200_000),
        }
    return out


def criacao():
    out = {}
    for d in (1, 10, 20):
        cls, inh = type(r.make_chain(d)), type(r.inherited_only(d))
        out[str(d)] = {"instanciar_ns": ns(cls, 500_000)}
    return out


def vazamento_de_interface():
    import collections
    attrs = lambda c: len([a for a in dir(c) if not a.startswith("_")])
    return {
        "metodos_publicos_StackByInheritance": attrs(r.StackByInheritance),
        "metodos_publicos_Stack_composicao": attrs(r.Stack),
    }


R = {"ambiente": {"python": platform.python_version(), "so": platform.platform()},
     "profundidade": profundidade(), "criacao": criacao(), "interface": vazamento_de_interface()}
json.dump(R, open("resultados.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(R, indent=1, ensure_ascii=False))
