"""Artigo 4 da série de arquitetura: pipes and filters.

Linhas de pedido "usuario;sku;qtd;preco_centavos" passam por: parse -> validar -> enriquecer -> agregar.
O mesmo pipeline escrito de quatro jeitos e com três políticas para registro inválido.
"""
from __future__ import annotations

import hashlib
from collections import defaultdict
from typing import Iterable, Iterator


def gen_lines(n: int, bad_every: int = 0) -> Iterator[str]:
    for i in range(n):
        if bad_every and i % bad_every == bad_every - 1:
            yield f"u{i % 50};sku{i % 10};abc;{100 + i % 7}"      # quantidade inválida
        else:
            yield f"u{i % 50};sku{i % 10};{1 + i % 5};{100 + i % 7}"


# ---- filtros como geradores (cada um lê um fluxo e escreve outro) -------------------------------------------------
def parse(lines: Iterable[str], dead: list | None = None) -> Iterator[tuple]:
    for ln in lines:
        try:
            u, sku, q, p = ln.split(";")
            yield u, sku, int(q), int(p)
        except ValueError:
            if dead is None:
                raise
            dead.append(ln)                                       # fila de rejeitados


def validate(rows: Iterable[tuple]) -> Iterator[tuple]:
    for r in rows:
        if r[2] > 0 and r[3] >= 0:
            yield r


def enrich(rows: Iterable[tuple]) -> Iterator[tuple]:
    for u, sku, q, p in rows:
        yield u, sku, q * p


def aggregate(rows: Iterable[tuple]) -> dict[str, int]:
    out: dict[str, int] = defaultdict(int)
    for u, _sku, total in rows:
        out[u] += total
    return dict(out)


def run_generators(lines, dead=None) -> dict[str, int]:
    return aggregate(enrich(validate(parse(lines, dead))))


# ---- a mesma coisa, materializando cada etapa --------------------------------------------------------------------------
def run_lists(lines, dead=None) -> dict[str, int]:
    parsed = list(parse(lines, dead))
    valid = list(validate(parsed))
    enriched = list(enrich(valid))
    return aggregate(enriched)


# ---- fundido: um laço só, sem fronteiras entre os filtros -----------------------------------------------------------------
def run_fused(lines, dead=None) -> dict[str, int]:
    out: dict[str, int] = defaultdict(int)
    for ln in lines:
        try:
            u, _sku, q, p = ln.split(";")
            q, p = int(q), int(p)
        except ValueError:
            if dead is None:
                raise
            dead.append(ln)
            continue
        if q > 0 and p >= 0:
            out[u] += q * p
    return dict(out)


# ---- cadeia de k filtros de identidade (para medir o custo de cada fronteira) -------------------------------------------------
def identity_stage(rows: Iterable) -> Iterator:
    for r in rows:
        yield r


def chain_generators(rows: Iterable, k: int) -> Iterable:
    for _ in range(k):
        rows = identity_stage(rows)
    return rows


def chain_map(rows: Iterable, k: int) -> Iterable:
    ident = lambda x: x
    for _ in range(k):
        rows = map(ident, rows)
    return rows


# ---- etapa pesada, para o experimento de paralelismo ----------------------------------------------------------------------------
def heavy(x: int, rounds: int = 300) -> int:
    h = x.to_bytes(8, "little")
    for _ in range(rounds):
        h = hashlib.sha256(h).digest()
    return h[0]
