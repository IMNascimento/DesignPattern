"""Duas métricas simples, calculadas sobre o AST, para falar de coesão e acoplamento com números.

- lcom4(classe): quantos grupos de métodos não compartilham estado nem se chamam.
  1 = coeso; 2 ou mais = a classe é, na prática, várias classes juntas.
- max_chain(codigo): o maior encadeamento de atributos a partir de um objeto que não é `self`
  (a.b.c.d tem 3), um indicador da Lei de Demeter.
"""
from __future__ import annotations

import ast


def _self_attrs(fn: ast.FunctionDef) -> set[str]:
    """Atributos acessados pelo primeiro parâmetro (`self`, ou `a` em Fraction)."""
    args = fn.args.posonlyargs + fn.args.args
    if not args:
        return set()
    me = args[0].arg
    out = set()
    for n in ast.walk(fn):
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == me:
            out.add(n.attr)
    return out


def lcom4(cls: ast.ClassDef) -> int:
    methods = [n for n in cls.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
               and n.name not in ("__init__", "__repr__", "__str__")]
    if not methods:
        return 0
    names = {m.name for m in methods}
    attrs = {m.name: _self_attrs(m) for m in methods}
    parent = {m.name: m.name for m in methods}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        parent[find(a)] = find(b)

    for m in methods:
        for other in methods:
            if m is other:
                continue
            shared = (attrs[m.name] - names) & (attrs[other.name] - names)
            calls = other.name in attrs[m.name] or m.name in attrs[other.name]
            if shared or calls:
                union(m.name, other.name)
    return len({find(m.name) for m in methods})


def lcom4_of_source(src: str) -> dict[str, int]:
    tree = ast.parse(src)
    return {n.name: lcom4(n) for n in ast.walk(tree) if isinstance(n, ast.ClassDef)}


def max_chain(src: str) -> int:
    """Maior número de atributos encadeados, sem contar chamadas de método no fim."""
    best = 0
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, ast.Attribute):
            depth, cur = 0, n
            while isinstance(cur, ast.Attribute):
                depth += 1
                cur = cur.value
            if isinstance(cur, ast.Name):
                if cur.id == "self":      # self.x é o próprio objeto, não conta como salto
                    depth -= 1
                best = max(best, depth)
    return best
