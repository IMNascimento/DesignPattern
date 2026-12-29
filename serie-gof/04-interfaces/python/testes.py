"""Testes de comportamento. Rode: python3 testes.py"""
import pagamentos as p


def test_adapters_give_the_same_answer_through_one_interface():
    for gw in (p.LegacyBankAdapter(p.LegacyBankSdk()), p.ModernPspAdapter(p.ModernPspSdk())):
        assert gw.charge(25_00, "BRL", "ok-123").ok is True
        assert gw.charge(25_00, "BRL", "bad-123").ok is False
        assert gw.charge(2_000_00, "BRL", "ok-123").ok is False   # acima do limite dos dois


def test_unit_mismatch_without_adapter_charges_100x():
    sdk = p.LegacyBankSdk()
    # chamar o SDK com centavos como se fossem reais passa do limite e recusa um pagamento de R$ 25
    assert sdk.make_payment(25_00, "ok-1")["status"] == "DENIED"
    assert sdk.make_payment(25_00 / 100, "ok-1")["status"] == "APPROVED"


def test_modern_sdk_rejects_uppercase_currency_adapter_fixes_it():
    try:
        p.ModernPspSdk().create_charge(100, "BRL", "ok-1")
    except AssertionError:
        pass
    else:
        raise AssertionError("o SDK deveria recusar maiúsculas")
    assert p.ModernPspAdapter(p.ModernPspSdk()).charge(100, "BRL", "ok-1").ok


def build(gateway):
    inv, ship, led, mail = p.Inventory({"A": 3}), p.Shipping(), p.Ledger(), p.Mailer()
    return inv, led, mail, p.CheckoutFacade(inv, gateway, ship, led, mail), ship


def test_facade_happy_path():
    inv, led, mail, f, _ = build(p.ModernPspAdapter(p.ModernPspSdk()))
    r = f.place_order(p.Order("A", 2, 5_000, "a@x.com", "ok-1"))
    assert r.ok and r.tracking == "TRK-A-2" and inv.stock["A"] == 1
    assert len(led.entries) == 1 and len(mail.sent) == 1


def test_facade_compensates_when_payment_fails():
    inv, led, mail, f, _ = build(p.ModernPspAdapter(p.ModernPspSdk()))
    r = f.place_order(p.Order("A", 2, 5_000, "a@x.com", "bad-1"))
    assert not r.ok and r.reason == "pagamento recusado"
    assert inv.stock["A"] == 3          # a reserva foi devolvida
    assert not led.entries and not mail.sent


def test_facade_out_of_stock():
    inv, led, mail, f, _ = build(p.LegacyBankAdapter(p.LegacyBankSdk()))
    assert f.place_order(p.Order("A", 9, 100, "a@x.com", "ok-1")).reason == "sem estoque"


def test_manual_flow_equals_facade():
    for token in ("ok-1", "bad-1"):
        inv1, led1, mail1, f, ship = build(p.ModernPspAdapter(p.ModernPspSdk()))
        inv2, led2, mail2 = p.Inventory({"A": 3}), p.Ledger(), p.Mailer()
        o = p.Order("A", 2, 5_000, "a@x.com", token)
        r1 = f.place_order(o)
        r2 = p.place_order_manually(inv2, p.ModernPspAdapter(p.ModernPspSdk()), p.Shipping(), led2, mail2, o)
        assert r1 == r2 and inv1.stock == inv2.stock and led1.entries == led2.entries and mail1.sent == mail2.sent


def test_bridge_matches_explosion_of_classes():
    channels = {"email": p.EmailChannel(), "sms": p.SmsChannel(), "slack": p.SlackChannel()}
    explosion = {("Alert", "email"): p.AlertEmail(), ("Alert", "sms"): p.AlertSms(), ("Alert", "slack"): p.AlertSlack(),
                 ("Report", "email"): p.ReportEmail(), ("Report", "sms"): p.ReportSms(), ("Report", "slack"): p.ReportSlack()}
    for abstraction in (p.Alert, p.Report):
        for name, ch in channels.items():
            long_subject = "servidor fora do ar " * 5
            assert abstraction(ch).send("ops", long_subject) == explosion[(abstraction.__name__, name)].send("ops", long_subject)


def test_bridge_new_channel_needs_one_class_not_two():
    class Teams(p.Channel):
        def deliver(self, to, text):
            return f"[teams] {to}: {text}"
    assert p.Alert(Teams()).send("ops", "x") == "[teams] ops: ALERTA: x"
    assert p.Report(Teams()).send("ops", "x") == "[teams] ops: Relatório diário: x"


def test_float_translation_in_the_adapter_can_lose_a_cent():
    # 19,99 em reais vira 1998 centavos quando o SDK multiplica por 100 em ponto flutuante
    assert int(19.99 * 100) == 1998
    rec = p.LegacyBankAdapter(p.LegacyBankSdk()).charge(1999, "BRL", "ok-1")
    assert rec.id == "LB-1998"   # o adaptador traduziu certo; a perda está na conversão que o SDK faz


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
