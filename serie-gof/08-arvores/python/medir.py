"""Medições do artigo 8. Rode: python3 medir.py  (gera resultados.json)"""
import gc, json, math, platform, timeit, tracemalloc

import arvore as t


def ns(fn, number, rounds=7):
    return min(timeit.timeit(fn, number=number) / number * 1e9 for _ in range(rounds))


def slope(xs, ys):
    lx, ly = [math.log(x) for x in xs], [math.log(y) for y in ys]
    mx, my = sum(lx) / len(lx), sum(ly) / len(ly)
    return sum((a - mx) * (b - my) for a, b in zip(lx, ly)) / sum((a - mx) ** 2 for a in lx)


def drain(it):
    for _ in it:
        pass


def balanced():
    tree = t.make_balanced(10, 2)           # 2047 nós
    big = t.make_balanced(5, 8)             # 37449 nós
    out = {}
    for name, root in (("n2047", tree), ("n37449", big)):
        n = t.count_nodes(root)
        number = max(5, 200_000 // n)
        row = {"nos": n}
        row["tamanho_recursivo_ns_por_no"] = ns(root.size, number) / n
        row["tamanho_iterativo_ns_por_no"] = ns(lambda: t.size_iterative(root), number) / n
        row["gerador_recursivo_ns_por_no"] = ns(lambda: drain(t.walk_recursive(root)), number) / n
        row["gerador_pilha_ns_por_no"] = ns(lambda: drain(t.walk_stack(root)), number) / n
        row["classe_iterador_ns_por_no"] = ns(lambda: drain(t.TreeIterator(root)), number) / n
        row["largura_ns_por_no"] = ns(lambda: drain(t.walk_bfs(root)), number) / n
        out[name] = row
    return out


def deep_chain():
    depths = [100, 200, 400, 800]
    out = {"profundidade": depths, "recursivo_ns_por_no": [], "pilha_ns_por_no": []}
    for d in depths:
        root = t.make_chain(d)
        n = t.count_nodes(root)
        number = max(5, 20_000 // n)
        out["recursivo_ns_por_no"].append(ns(lambda: drain(t.walk_recursive(root)), number) / n)
        out["pilha_ns_por_no"].append(ns(lambda: drain(t.walk_stack(root)), number) / n)
    out["expoente_recursivo_na_profundidade"] = slope(depths, out["recursivo_ns_por_no"])
    out["expoente_pilha_na_profundidade"] = slope(depths, out["pilha_ns_por_no"])
    return out


def cache():
    plain = t.make_balanced(5, 8)
    cached = t.make_balanced(5, 8, t.CachedDirectory, t.CachedFile)
    n = t.count_nodes(plain)
    cached.size()
    leaf = next(x for x in t.walk_stack(cached) if isinstance(x, t.CachedFile))
    depth = 0
    p = leaf.parent
    while p is not None:
        depth += 1
        p = p.parent

    def edit_and_read():
        leaf.resize(leaf.size_bytes + 1)
        return cached.size()

    # o custo de uma edição seguida de leitura: invalida os ancestrais e refaz só o caminho sujo
    return {"nos": n, "profundidade_da_folha": depth,
            "sem_cache_us": ns(plain.size, 20) / 1000,
            "com_cache_acerto_ns": ns(cached.size, 200_000),
            "edicao_mais_leitura_us": ns(edit_and_read, 200) / 1000}


def lazy():
    tree = t.make_balanced(5, 8)
    n = t.count_nodes(tree)
    target = tree.children[0].name           # o segundo nó da pré-ordem
    pred = lambda node: node.name == target
    out = {"nos": n}
    out["preguicoso_ns"] = ns(lambda: t.find_first(tree, pred), 20_000)
    out["ansioso_us"] = ns(lambda: t.find_first_eager(tree, pred), 50) / 1000
    for name, fn in (("preguicoso", t.find_first), ("ansioso", t.find_first_eager)):
        gc.collect()
        tracemalloc.start()
        fn(tree, pred)
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        out[f"{name}_pico_KB"] = peak / 1000
    return out


if __name__ == "__main__":
    r = {"python": platform.python_version(), "so": platform.platform(),
         "balanceada": balanced(), "cadeia_funda": deep_chain(), "cache": cache(), "busca": lazy()}
    json.dump(r, open("resultados.json", "w"), indent=2, ensure_ascii=False)
    print(json.dumps(r, indent=2, ensure_ascii=False))
