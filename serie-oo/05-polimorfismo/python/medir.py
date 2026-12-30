"""Medições do artigo 5 (OO). Rode: python3 medir.py  (gera resultados.json)"""
import json, platform, timeit

import notificacoes as n


def ns(fn, number, rounds=7):
    return min(timeit.timeit(fn, number=number) / number * 1e9 for _ in range(rounds))


class A:
    def f(self):
        return 1


def sitio_de_chamada():
    """Custo por chamada de o.f() num laço sobre objetos de k classes diferentes, intercaladas."""
    out = {}
    for k in (1, 2, 4, 8, 16):
        classes = [type(f"C{i}", (A,), {"f": (lambda self, i=i: i)}) for i in range(k)]
        objs = [classes[i % k]() for i in range(1024)]
        out[str(k)] = ns(lambda: [o.f() for o in objs], 2000) / len(objs)
    return out


def despacho_por_tipo():
    xs = [3, "abc", [1, 2], 1.5] * 256
    objs = [type(f"T{i}", (), {"d": (lambda self, i=i: "k")})() for i in range(4)] * 256
    return {
        "metodo_virtual_4_tipos": ns(lambda: [o.d() for o in objs], 2000) / len(objs),
        "isinstance_4_ramos": ns(lambda: [n.kind_ifs(x) for x in xs], 400) / len(xs),
        "singledispatch_4_tipos": ns(lambda: [n.kind(x) for x in xs], 400) / len(xs),
    }


def contrato():
    return {"violacoes_StrictSms": len(n.check_contract(n.StrictSms)),
            "violacoes_SilentNotifier": len(n.check_contract(n.SilentNotifier)),
            "violacoes_Email": len(n.check_contract(n.EmailNotifier))}


R = {"ambiente": {"python": platform.python_version(), "so": platform.platform()},
     "sitio_de_chamada_ns_por_chamada": sitio_de_chamada(), "despacho_por_tipo_ns": despacho_por_tipo(),
     "contrato": contrato()}
json.dump(R, open("resultados.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(R, indent=1, ensure_ascii=False))
