"""Testes de comportamento. Rode: python3 testes.py"""
import gc
import weakref

import eventos as e


def test_observers_are_notified_in_order():
    s, log = e.Subject(), []
    s.attach(lambda ev: log.append(("a", ev)))
    s.attach(lambda ev: log.append(("b", ev)))
    s.notify("pago")
    assert log == [("a", "pago"), ("b", "pago")]


def test_naive_subject_stops_at_the_first_failure():
    s, log = e.Subject(), []
    s.attach(lambda ev: log.append("a"))
    s.attach(lambda ev: 1 / 0)
    s.attach(lambda ev: log.append("c"))
    try:
        s.notify("x")
    except ZeroDivisionError:
        assert log == ["a"]          # o terceiro observador nunca foi avisado
    else:
        raise AssertionError


def test_robust_subject_continues_and_reports():
    s, log = e.RobustSubject(), []
    s.attach(lambda ev: log.append("a"))
    s.attach(lambda ev: 1 / 0)
    s.attach(lambda ev: log.append("c"))
    errors = s.notify("x")
    assert log == ["a", "c"] and len(errors) == 1 and isinstance(errors[0][1], ZeroDivisionError)


def test_unsubscribing_during_notify_skips_an_observer_unless_iterating_a_copy():
    for cls, expected in ((e.Subject, ["a", "c"]), (e.SafeSubject, ["a", "b", "c"])):
        s, log = cls(), []

        def a(ev):
            log.append("a"); s.detach(a)

        def b(ev):
            log.append("b")

        def c(ev):
            log.append("c")

        for fn in (a, b, c):
            s.attach(fn)
        s.notify("x")
        assert log == expected, (cls.__name__, log)


def test_strong_refs_keep_a_forgotten_listener_alive_weak_refs_do_not():
    strong, weak = e.Subject(), e.WeakSubject()
    l1, l2 = e.Listener(), e.Listener()
    strong.attach(l1.on_event)
    weak.attach(l2)
    r1, r2 = weakref.ref(l1), weakref.ref(l2)
    del l1, l2
    gc.collect()
    assert r1() is not None      # o assunto ainda segura o observador esquecido
    assert r2() is None          # com referência fraca, ele foi coletado
    assert weak.notify("x") == 0


def test_weak_subject_delivers_to_live_observers():
    w, l = e.WeakSubject(), e.Listener()
    w.attach(l)
    assert w.notify("pago") == 1 and l.seen == ["pago"]


def test_mediator_users_never_reference_each_other():
    room = e.ChatRoom()
    ana, bia, caio = e.User("ana"), e.User("bia"), e.User("caio")
    for u in (ana, bia, caio):
        room.join(u)
    assert ana.say("oi") == 2
    assert bia.inbox == [("ana", "oi")] and caio.inbox == [("ana", "oi")] and not ana.inbox
    assert ana.say("só você", to="bia") == 1 and caio.inbox == [("ana", "oi")]
    for u in (ana, bia, caio):
        others = [v for v in (ana, bia, caio) if v is not u]
        assert all(o not in vars(u).values() for o in others)   # nenhuma referência direta


def test_mediator_enforces_rules_in_one_place():
    room = e.ChatRoom()
    ana, bia = e.User("ana"), e.User("bia")
    room.join(ana); room.join(bia)
    room.muted.add("ana")
    assert ana.say("oi") == 0 and not bia.inbox


def test_direct_mesh_and_mediator_deliver_the_same_messages():
    names = ["u1", "u2", "u3", "u4"]
    direct = [e.DirectUser(n) for n in names]
    e.connect_all(direct)
    room, users = e.ChatRoom(), [e.User(n) for n in names]
    for u in users:
        room.join(u)
    direct[0].say("oi"); users[0].say("oi")
    for d, u in zip(direct, users):
        assert d.inbox == u.inbox


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
