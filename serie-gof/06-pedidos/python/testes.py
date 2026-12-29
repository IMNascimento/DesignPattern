"""Testes de comportamento. Rode: python3 testes.py"""
import random

import pedidos as p


def req(**kw):
    base = dict(ip="1.1.1.1", user="ana", body="oi")
    base.update(kw)
    return p.Request(**base)


def all_chains(limit=3):
    classic = p.classic_chain(limit)
    mw = p.build_middleware([p.auth_mw, p.rate_mw(limit), p.validation_mw], p.final_view)
    rl = p.RateLimitHandler(limit)
    seen_flat = {}

    def flat_rate(r):
        seen_flat[r.ip] = seen_flat.get(r.ip, 0) + 1
        return p.Response(429, "muitas requisições") if seen_flat[r.ip] > limit else None

    checks = [lambda r: None if r.user else p.Response(401, "não autenticado"), flat_rate,
              lambda r: None if r.body.strip() else p.Response(422, "corpo vazio")]
    return classic.handle, mw, lambda r: p.run_flat(checks, r)


def test_three_chain_styles_agree():
    rng = random.Random(3)
    a, b, c = all_chains(), all_chains(), all_chains()
    for _ in range(500):
        r = req(ip=rng.choice(["1.1.1.1", "2.2.2.2"]), user=rng.choice(["ana", None]), body=rng.choice(["oi", " ", ""]))
        assert a[0](r) == b[1](r) == c[2](r)


def test_chain_stops_at_first_rejection():
    handler = p.classic_chain(limit=1)
    rate = handler._next
    handler.handle(req(user=None))
    assert rate.seen == {}                       # reprovou na autenticação; o limite nem foi consultado
    handler.handle(req()); handler.handle(req())
    assert rate.seen == {"1.1.1.1": 2}


def test_order_of_the_chain_changes_the_answer():
    r = req(user=None, body="")
    a = p.build_middleware([p.auth_mw, p.validation_mw], p.final_view)(r)
    b = p.build_middleware([p.validation_mw, p.auth_mw], p.final_view)(r)
    assert (a.status, b.status) == (401, 422)


def test_command_do_undo_redo():
    doc = p.Document(["a", "b", "c"])
    h = p.CommandHistory(doc)
    h.execute(p.InsertLine(1, "x"))
    h.execute(p.ReplaceLine(0, "A"))
    h.execute(p.DeleteLine(3))
    assert doc.lines == ["A", "x", "b"]
    h.undo(); h.undo(); h.undo()
    assert doc.lines == ["a", "b", "c"] and not h.undo()
    h.redo(); h.redo(); h.redo()
    assert doc.lines == ["A", "x", "b"] and not h.redo()


def test_macro_undoes_in_reverse_order():
    doc = p.Document(["a"])
    h = p.CommandHistory(doc)
    h.execute(p.Macro([p.InsertLine(1, "b"), p.InsertLine(2, "c"), p.ReplaceLine(0, "A")]))
    assert doc.lines == ["A", "b", "c"]
    h.undo()
    assert doc.lines == ["a"]


def test_commands_and_mementos_agree_on_random_edits():
    rng = random.Random(11)
    for _ in range(40):
        base = [f"line{i}" for i in range(rng.randint(0, 6))]
        d1, d2 = p.Document(base), p.Document(base)
        h1, h2 = p.CommandHistory(d1), p.SnapshotHistory(d2)
        for _ in range(30):
            n = len(d1.lines)
            kind = rng.choice(["ins", "del", "rep"] if n else ["ins"])
            text = f"t{rng.randint(0, 999)}"
            i = rng.randint(0, n) if kind == "ins" else rng.randint(0, max(n - 1, 0))
            cmd = {"ins": lambda: p.InsertLine(i, text), "del": lambda: p.DeleteLine(i), "rep": lambda: p.ReplaceLine(i, text)}[kind]()
            h1.execute(cmd)
            h2.execute({"ins": lambda d: d.lines.insert(i, text), "del": lambda d: d.lines.pop(i), "rep": lambda d: d.lines.__setitem__(i, text)}[kind])
            assert d1.lines == d2.lines
            if rng.random() < 0.3:
                assert h1.undo() == h2.undo() and d1.lines == d2.lines
            if rng.random() < 0.15:
                assert h1.redo() == h2.redo() and d1.lines == d2.lines


def test_memento_shares_line_strings():
    doc = p.Document([f"line{i}" for i in range(100)])
    snap = doc.save()
    assert all(a is b for a, b in zip(doc.lines, snap))   # a cápsula não copia as strings


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
