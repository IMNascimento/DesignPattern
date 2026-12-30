"""Medições do artigo 7 (OO). Rode: python3 medir.py  (gera resultados.json)"""
import json, platform, timeit
from collections import namedtuple
from dataclasses import dataclass, replace

import dinheiro as d


def ns(fn, number, rounds=9):
    return min(timeit.timeit(fn, number=number) / number * 1e9 for _ in range(rounds))


class Plain:
    def __init__(self, cents, currency="BRL"):
        self.cents, self.currency = cents, currency


@dataclass
class DC:
    cents: int
    currency: str = "BRL"


@dataclass(slots=True)
class DCS:
    cents: int
    currency: str = "BRL"


@dataclass(frozen=True)
class DCF:
    cents: int
    currency: str = "BRL"


@dataclass(frozen=True, slots=True)
class DCFS:
    cents: int
    currency: str = "BRL"


NT = namedtuple("NT", "cents currency")


def criacao():
    return {
        "classe_comum": ns(lambda: Plain(1000), 500_000),
        "dataclass": ns(lambda: DC(1000), 500_000),
        "dataclass_slots": ns(lambda: DCS(1000), 500_000),
        "dataclass_frozen": ns(lambda: DCF(1000), 500_000),
        "dataclass_frozen_slots": ns(lambda: DCFS(1000), 500_000),
        "namedtuple": ns(lambda: NT(1000, "BRL"), 500_000),
        "Money_com_validacao": ns(lambda: d.Money(1000), 500_000),
    }


def alterar():
    m, f = d.Money(1000), DCFS(1000)
    p = Plain(1000)
    def mut():
        p.cents = 1001
    return {
        "mutar_campo_classe_comum": ns(mut, 1_000_000),
        "novo_valor_via_construtor": ns(lambda: DCFS(1001), 500_000),
        "novo_valor_via_replace": ns(lambda: replace(f, cents=1001), 200_000),
        "Money_with_cents": ns(lambda: m.with_cents(1001), 200_000),
    }


def igualdade_e_hash():
    a, b = d.Money(1000), d.Money(1000)
    o1, o2 = d.Order(7), d.Order(7)
    big = {d.Money(i) for i in range(10_000)}
    probe = d.Money(5000)
    tup = {(i, "BRL") for i in range(10_000)}
    return {
        "Money_eq_ns": ns(lambda: a == b, 1_000_000),
        "Order_eq_ns": ns(lambda: o1 == o2, 1_000_000),
        "Money_hash_ns": ns(lambda: hash(a), 1_000_000),
        "Order_hash_ns": ns(lambda: hash(o1), 1_000_000),
        "set_contem_Money_ns": ns(lambda: probe in big, 1_000_000),
        "set_contem_tupla_ns": ns(lambda: (5000, "BRL") in tup, 1_000_000),
    }


R = {"ambiente": {"python": platform.python_version(), "so": platform.platform()},
     "criar_ns": criacao(), "alterar_ns": alterar(), "igualdade_hash_ns": igualdade_e_hash()}
json.dump(R, open("resultados.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(R, indent=1, ensure_ascii=False))
