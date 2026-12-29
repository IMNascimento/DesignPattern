"""Medições do artigo 9. Rode: python3 medir.py  (gera resultados.json)"""
import json, platform, random, timeit

import expressoes as e

ENV = {"x": 3.0, "y": -2.0, "z": 0.5}


def ns(fn, number, rounds=7):
    return min(timeit.timeit(fn, number=number) / number * 1e9 for _ in range(rounds))


def main():
    rng = random.Random(1)
    tree = e.random_tree(rng, 1000)
    n = tree.accept(e.CountVisitor())
    text = tree.accept(e.PrintVisitor())
    visitor = e.EvalVisitor(ENV)
    fn = e.compile_expr(tree)
    assert tree.eval(ENV) == tree.accept(visitor) == e.eval_dispatch(tree, ENV) == e.eval_match(tree, ENV) == fn(ENV)

    per_node = lambda t_ns: t_ns / n
    out = {"nos": n, "texto_caracteres": len(text)}
    out["avaliar_ns_por_no"] = {
        "interpreter_metodo_eval": per_node(ns(lambda: tree.eval(ENV), 300)),
        "visitor_accept": per_node(ns(lambda: tree.accept(visitor), 300)),
        "singledispatch": per_node(ns(lambda: e.eval_dispatch(tree, ENV), 300)),
        "match": per_node(ns(lambda: e.eval_match(tree, ENV), 300)),
        "compilado_pelo_python": per_node(ns(lambda: fn(ENV), 3000)),
    }
    out["custos_unicos_us"] = {
        "analisar_texto": ns(lambda: e.parse(text), 30) / 1000,
        "gerar_e_compilar": ns(lambda: e.compile_expr(tree), 30) / 1000,
        "simplificar": ns(lambda: tree.accept(e.SimplifyVisitor()), 100) / 1000,
        "imprimir": ns(lambda: tree.accept(e.PrintVisitor()), 100) / 1000,
    }
    t_eval = ns(lambda: tree.eval(ENV), 300) / 1000
    t_fn = ns(lambda: fn(ENV), 3000) / 1000
    t_comp = out["custos_unicos_us"]["gerar_e_compilar"]
    out["avaliar_us"] = {"interpreter": t_eval, "compilado": t_fn}
    out["compilar_se_paga_depois_de"] = t_comp / (t_eval - t_fn)
    out["reanalisar_a_cada_vez_us"] = out["custos_unicos_us"]["analisar_texto"] + t_eval
    out["analisar_uma_vez_us"] = t_eval
    simples = tree.accept(e.SimplifyVisitor())
    out["simplificacao"] = {"antes": n, "depois": simples.accept(e.CountVisitor())}
    return out


if __name__ == "__main__":
    r = {"python": platform.python_version(), "so": platform.platform(), **main()}
    json.dump(r, open("resultados.json", "w"), indent=2, ensure_ascii=False)
    print(json.dumps(r, indent=2, ensure_ascii=False))
