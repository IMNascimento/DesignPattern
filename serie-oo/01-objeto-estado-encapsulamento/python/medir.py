"""Medições do artigo 1 (OO). Rode: python3 medir.py  (gera resultados.json)"""
import gc, json, platform, sys, timeit, tracemalloc
from collections import namedtuple

import contas as c


def ns(fn, number, rounds=9):
    return min(timeit.timeit(fn, number=number) / number * 1e9 for _ in range(rounds))


def mem_per_object(make, n=200_000):
    gc.collect()
    tracemalloc.start()
    base = tracemalloc.get_traced_memory()[0]
    keep = [make(i) for i in range(n)]
    cur = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()
    del keep
    return (cur - base) / n


def memoria():
    NT = namedtuple("NT", "owner balance limit closed")
    makers = {
        "classe_com_dict": lambda i: c.DictPoint("ana", i, 0, False),
        "classe_com_slots": lambda i: c.SlotsPoint("ana", i, 0, False),
        "dataclass_slots": lambda i: c.DataclassSlotsPoint("ana", i, 0, False),
        "dataclass_frozen_slots": lambda i: c.FrozenPoint("ana", i, 0, False),
        "namedtuple": lambda i: NT("ana", i, 0, False),
        "tupla": lambda i: ("ana", i, 0, False),
        "dict": lambda i: {"owner": "ana", "balance": i, "limit": 0, "closed": False},
    }
    return {k: mem_per_object(m) for k, m in makers.items()}


def acesso():
    p, s, pr, d = c.PlainPoint(5), c.SlotsPoint("a", 5, 0, False), c.PropertyPoint(5), c.DictPoint("a", 5, 0, False)
    return {
        "atributo_simples": ns(lambda: p.balance, 2_000_000),
        "atributo_slots": ns(lambda: s.balance, 2_000_000),
        "property": ns(lambda: pr.balance, 2_000_000),
        "escrita_simples": ns(lambda: setattr(d, "balance", 6), 1_000_000),
        "escrita_slots": ns(lambda: setattr(s, "balance", 6), 1_000_000),
        "referencia_lambda_vazia": ns(lambda: None, 2_000_000),
    }


def validacao():
    bag = c.BagAccount("a", limit=10**12)

    def bag_withdraw():
        bag.balance -= 1
        bag.history.append(-1)

    acc = c.Account("a", limit=10**12)
    return {
        "mexer_nos_campos": ns(bag_withdraw, 500_000),
        "withdraw_com_regra": ns(lambda: acc.withdraw(1), 500_000),
    }


def historico():
    out = {}
    for n in (10, 1_000, 100_000):
        a = c.Account("a")
        for _ in range(n):
            a.deposit(1)
        reps = 20_000 if n <= 1_000 else 200
        out[str(n)] = {
            "copia_tuple_ns": ns(lambda: a.history, reps, 5),
            "iter_ns": ns(lambda: a.history_iter(), reps, 5),
        }
    return out


def tamanho_instancia():
    d, s = c.DictPoint("ana", 5, 0, False), c.SlotsPoint("ana", 5, 0, False)
    return {
        "dict_objeto_mais_dict_bytes": sys.getsizeof(d) + sys.getsizeof(d.__dict__),
        "slots_objeto_bytes": sys.getsizeof(s),
    }


R = {
    "ambiente": {"python": platform.python_version(), "so": platform.platform()},
    "memoria_bytes_por_objeto": memoria(),
    "tamanho_getsizeof": tamanho_instancia(),
    "acesso_ns": acesso(),
    "validacao_ns": validacao(),
    "historico": historico(),
}
json.dump(R, open("resultados.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(R, indent=1, ensure_ascii=False))
