"""Medições do artigo 5 (arquitetura). Rode: python3 medir.py  (gera resultados.json)"""
import ast, inspect, json, platform, time, timeit

import dominio as d


def ms(fn, number=1, rounds=5):
    return min(timeit.timeit(fn, number=number) / number * 1000 for _ in range(rounds))


def custo_por_tamanho():
    out = {}
    for n in (10, 1000, 20000):
        db = d.new_db()
        repo = d.OrderRepository(db)
        repo.create(1)
        db.execute("begin")
        db.executemany("insert into order_items values (1, ?, 1, 1)", [(f"s{i}",) for i in range(n)])
        db.execute("commit")
        db.execute("insert into orders values (2, 'open', 0)")
        db.execute("begin")
        db.executemany("insert into order_items values (2, ?, 1, 1)", [(f"s{i}",) for i in range(n)])
        db.execute("commit")
        counter = [0]

        def agregado():
            o = repo.load(1)
            counter[0] += 1
            o.add_item(f"new{counter[0]}", 1, 1)
            repo.save(o)

        def separado():
            counter[0] += 1
            d.add_item_separate(db, 2, f"new{counter[0]}", 1, 1)

        reps = 30 if n >= 20000 else 200
        out[str(n)] = {"agregado_load_add_save_ms": ms(agregado, reps, 3), "separado_ms": ms(separado, reps, 3)}
    return out


def custo_do_bloqueio():
    res = {}
    for label, opt in (("sem_versao", False), ("com_versao", True)):
        db = d.new_db()
        repo = d.OrderRepository(db, optimistic=opt)
        repo.create(1)
        o = repo.load(1)
        o.add_item("A", 1, 1)

        def go():
            repo.save(o)
        res[f"salvar_pedido_pequeno_{label}_us"] = ms(go, 2000, 3) * 1000
    return res


def acl():
    c = d.SalesCustomer(7, "Ana S.", "enterprise")
    return {"traducao_us": ms(lambda: d.to_billing_account(c, "123"), 200_000) * 1000}


def linhas():
    def loc(obj):
        return len([l for l in inspect.getsource(obj).split("\n") if l.strip() and not l.strip().startswith(("#", '"""'))])
    return {"Order_agregado": loc(d.Order), "OrderRepository": loc(d.OrderRepository), "add_item_separate_funcao": loc(d.add_item_separate)}


R = {"ambiente": {"python": platform.python_version(), "so": platform.platform()},
     "adicionar_item_ms": custo_por_tamanho(), "bloqueio": custo_do_bloqueio(), "acl": acl(), "linhas_de_codigo": linhas()}
json.dump(R, open("resultados.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(R, indent=1, ensure_ascii=False))
