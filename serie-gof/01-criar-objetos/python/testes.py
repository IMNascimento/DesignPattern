"""Testes de comportamento dos três padrões. Rode: python3 testes.py"""
import notificacoes as n


def test_factory_method():
    assert n.EmailNotifier().notify("ana@x.com", "oi").startswith("email para ana@x.com")
    assert n.SmsNotifier().notify("+55", "x" * 500) == "sms para +55: " + "x" * 160
    assert n.CallableNotifier(n.EmailChannel).notify("a", "b") == "email para a: b"


def test_abstract_factory_family_stays_consistent():
    sms = n.send_welcome(n.SmsStack(), "+5511", "Ana", 0)
    mail = n.send_welcome(n.EmailStack(), "ana@x.com", "Ana", 0)
    assert sms == "[sms-gateway] +5511: Olá, Ana!"
    assert mail.startswith("[smtp] ana@x.com: Assunto:")
    # o limite vem da mesma família do canal
    assert n.send_welcome(n.SmsStack(), "+5511", "Ana", 30) == "limite excedido"
    assert n.send_welcome(n.EmailStack(), "a@x", "Ana", 30) != "limite excedido"


def test_builder_validates_and_is_immutable():
    base = n.MessageBuilder().to("a@x.com").subject("oi")
    m1 = base.body("um").build()
    m2 = base.body("dois").priority(1).build()
    assert (m1.body, m1.priority, m2.body, m2.priority) == ("um", 3, "dois", 1)  # base não mudou
    for bad in (lambda: n.MessageBuilder().subject("s").body("b").build(),
                lambda: base.body("b").priority(9).build(),
                lambda: n.MutableMessageBuilder().to("a").subject("s").build()):
        try:
            bad()
        except ValueError:
            continue
        raise AssertionError("deveria falhar")


def test_mutable_builder_shares_state():
    b = n.MutableMessageBuilder().to("a@x.com").subject("oi").body("1")
    m1 = b.build()
    b.body("2")
    assert m1.body == "1" and b.build().body == "2"
    shared = b
    shared.tag("x")
    assert b.build().tags == ("x",)  # alias: quem tem a referência muda o mesmo objeto


def test_equivalence_immutable_vs_mutable():
    a = n.MessageBuilder().to("a").to("b").cc("c").subject("s").body("b").attach("f").tag("t").priority(2).build()
    b = n.MutableMessageBuilder().to("a").to("b").cc("c").subject("s").body("b").attach("f").tag("t").priority(2).build()
    assert a == b


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
