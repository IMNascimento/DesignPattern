"""Testes de comportamento. Rode: python3 testes.py"""
import random

import pedidos as p


def test_strategies_agree_class_func_chain():
    for kind, cls in (("standard", p.StandardShipping), ("express", p.ExpressShipping), ("pickup", p.PickupShipping)):
        for w, d in ((1.0, 10.0), (7.5, 800.0)):
            a = cls().cost(w, d)
            assert a == p.SHIPPING_FUNCS[kind](w, d) == p.shipping_if_chain(kind, w, d)
    for i in range(5):
        assert p.SHIPPING_FUNCS[f"carrier{i}"](2.0, 100.0) == p.shipping_if_chain(f"carrier{i}", 2.0, 100.0)


def test_checkout_swaps_strategy_at_runtime():
    c = p.Checkout(p.StandardShipping())
    base = c.total(100.0, 2.0, 100.0)
    c.shipping = p.PickupShipping()
    assert c.total(100.0, 2.0, 100.0) == 100.0 < base


def test_state_happy_path_and_illegal():
    o = p.Order()
    assert o.status == "pendente"
    o.pay(); o.ship(); o.deliver()
    assert o.status == "entregue"
    for bad in (o.pay, o.ship, o.cancel):
        try:
            bad()
        except p.IllegalTransition:
            continue
        raise AssertionError("deveria falhar")


def test_three_state_implementations_agree_on_random_events():
    rng = random.Random(7)
    events = ["pay", "ship", "deliver", "cancel"]
    for _ in range(300):
        a, b, c = p.Order(), p.TableOrder(), p.FlagOrder()
        for _ in range(8):
            ev = rng.choice(events)
            results = []
            for obj in (a, b, c):
                try:
                    (getattr(obj, ev)() if obj is a else obj.apply(ev))
                    results.append(("ok", obj.status))
                except p.IllegalTransition:
                    results.append(("erro", obj.status))
            assert results[0] == results[1] == results[2], (ev, results)


def test_template_method_csv_and_json():
    s1, s2 = p.MemoryStore(), p.MemoryStore()
    r1 = p.CsvImporter(s1).run("id,total\n1,10.5\n,3\n2,-1\n3,4")
    assert (r1.read, r1.valid, r1.saved) == (4, 2, 2) and [i["id"] for i in s1.items] == ["1", "3"]
    r2 = p.JsonImporter(s2).run('[{"id": 1, "total": 5}, {"id": 2, "total": 7, "currency": "USD"}]')
    assert (r2.read, r2.valid) == (2, 1)  # o gancho validate() foi sobrescrito


def test_function_version_matches_template():
    raw = p.make_csv(50)
    s = p.MemoryStore()
    a = p.CsvImporter(s).run(raw)
    saved = []
    b = p.run_import(lambda r: p.CsvImporter(s).parse(r), p.default_validate, p.default_transform, saved.extend, raw)
    assert a == b and saved == s.items[:b.saved]


def test_subclass_can_bypass_the_template():
    s = p.MemoryStore()
    r = p.SneakyImporter(s).run("id,total\n1,10\n,3")
    assert r.valid == r.read == 2  # a linha sem id passou: nada protege o esqueleto


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
