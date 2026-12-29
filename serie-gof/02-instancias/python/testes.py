"""Testes de comportamento. Rode: python3 testes.py"""
import threading

import editor as e


def hammer(cls, n_threads=16):
    got = []
    barrier = threading.Barrier(n_threads)

    def work():
        barrier.wait()
        got.append(cls())

    ts = [threading.Thread(target=work) for _ in range(n_threads)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    return got


def test_naive_singleton_races_under_threads():
    e.NaiveSettings._instance = None
    e.NaiveSettings.created = 0
    hammer(e.NaiveSettings)
    assert e.NaiveSettings.created > 1  # a corrida cria mais de uma inicialização


def test_locked_singleton_creates_once():
    e.LockedSettings._instance = None
    e.LockedSettings.created = 0
    got = hammer(e.LockedSettings)
    assert e.LockedSettings.created == 1 and len({id(x) for x in got}) == 1


def test_init_runs_again_trap():
    e.NaiveSettings._instance = None
    s = e.NaiveSettings()
    s.debug = True
    again = e.NaiveSettings()
    assert again is s and again.debug is False  # __init__ zerou o estado


def test_global_state_leaks_between_tests():
    e.reset_for_tests()
    e.settings.debug = True  # um teste muda o global...
    assert e.settings.debug is True
    # ...e o próximo teste, se não limpar, vê o estado sujo
    assert e.settings.debug is True
    e.reset_for_tests()
    assert e.settings.debug is False


def test_functools_cache_singleton():
    e.reset_for_tests()
    assert e.get_settings() is e.get_settings()


def test_prototype_shallow_shares_deep_does_not():
    doc = e.document_from_json(e.build_template_json(3, 2))
    sh, dp, cl = doc.shallow(), doc.deep(), doc.clone()
    sh.sections[0].paragraphs.append("novo")
    assert "novo" in doc.sections[0].paragraphs  # shallow vaza para o original
    dp.sections[1].paragraphs.append("x")
    cl.sections[2].paragraphs.append("y")
    assert "x" not in doc.sections[1].paragraphs and "y" not in doc.sections[2].paragraphs
    assert doc.deep() == doc.clone()


def test_registry_returns_independent_copies():
    reg = e.PrototypeRegistry()
    reg.register("a", e.document_from_json(e.build_template_json(2, 2)))
    d1, d2 = reg.create("a"), reg.create("a")
    d1.meta["k"] = 1
    assert "k" not in d2.meta and d1 is not d2


def test_flyweight_shares_and_matches_naive():
    f = e.StyleFactory()
    fw = e.build_text_flyweight(1000, f)
    nv = e.build_text_naive(1000)
    assert len(f) == 12
    assert len({id(g.style) for g in fw}) == 12 and len({id(g.style) for g in nv}) == 1000
    assert [(g.char, g.x, g.y, g.style) for g in fw] == [(g.char, g.x, g.y, g.style) for g in nv]


def test_heavy_flyweight_shares_metrics():
    fw, nv = e.build_heavy_flyweight(200), e.build_heavy_naive(200)
    assert len({id(g.style.metrics) for g in fw}) == 4
    assert len({id(g.style.metrics) for g in nv}) == 200
    assert [g.style for g in fw] == [g.style for g in nv]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
