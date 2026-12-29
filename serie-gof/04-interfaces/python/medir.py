"""Medições do artigo 4. Rode: python3 medir.py  (gera resultados.json)"""
import inspect, json, platform, timeit

import pagamentos as p


def ns(fn, number, rounds=9):
    return min(timeit.timeit(fn, number=number) / number * 1e9 for _ in range(rounds))


def adapter():
    legacy, modern = p.LegacyBankSdk(), p.ModernPspSdk()
    la, ma = p.LegacyBankAdapter(legacy), p.ModernPspAdapter(modern)

    class Wrap:  # um segundo adaptador por cima do primeiro, só para ver o custo de empilhar
        def __init__(self, inner): self.inner = inner
        def charge(self, a, c, t): return self.inner.charge(a, c, t)

    wa = Wrap(ma)
    return {
        "legado_direto": ns(lambda: legacy.make_payment(25.0, "ok-1"), 300_000),
        "legado_adaptado": ns(lambda: la.charge(2500, "BRL", "ok-1"), 300_000),
        "moderno_direto": ns(lambda: modern.create_charge(2500, "brl", "ok-1"), 300_000),
        "moderno_adaptado": ns(lambda: ma.charge(2500, "BRL", "ok-1"), 300_000),
        "so_criar_receipt": ns(lambda: p.Receipt("LB-1", True), 300_000),
        "moderno_dois_adaptadores": ns(lambda: wa.charge(2500, "BRL", "ok-1"), 300_000),
    }


def facade():
    def env():
        return p.Inventory({"A": 10**9}), p.ModernPspAdapter(p.ModernPspSdk()), p.Shipping(), p.Ledger(), p.Mailer()

    inv, gw, sh, led, ml = env()
    f = p.CheckoutFacade(inv, gw, sh, led, ml)
    ok, bad = p.Order("A", 2, 5000, "a@x.com", "ok-1"), p.Order("A", 2, 5000, "a@x.com", "bad-1")

    def via_facade():
        led.entries.clear(); ml.sent.clear()
        return f.place_order(ok)

    def via_manual():
        led.entries.clear(); ml.sent.clear()
        return p.place_order_manually(inv, gw, sh, led, ml, ok)

    src = [l for l in inspect.getsource(p.place_order_manually).splitlines()[1:] if l.strip() and not l.strip().startswith(('"""', '#'))]
    return {
        "caminho_feliz_ns": {"fachada": ns(via_facade, 100_000), "manual": ns(via_manual, 100_000)},
        "recusado_ns": {"fachada": ns(lambda: f.place_order(bad), 100_000), "manual": ns(lambda: p.place_order_manually(inv, gw, sh, led, ml, bad), 100_000)},
        "linhas_do_cliente": {"com_fachada": 1, "sem_fachada": len(src)},
    }


def bridge():
    ch, alert, flat = p.EmailChannel(), p.Alert(p.EmailChannel()), p.AlertEmail()
    msg = "servidor fora do ar"
    sizes = [(2, 3), (5, 5), (10, 10)]
    return {
        "enviar_ns": {"ponte": ns(lambda: alert.send("ops", msg), 500_000), "classe_por_combinacao": ns(lambda: flat.send("ops", msg), 500_000)},
        "classes": [{"abstracoes": m, "canais": n, "sem_ponte": m * n + 0, "com_ponte": m + n} for m, n in sizes],
    }


if __name__ == "__main__":
    r = {"python": platform.python_version(), "so": platform.platform(),
         "adapter_ns": adapter(), "facade": facade(), "bridge": bridge()}
    json.dump(r, open("resultados.json", "w"), indent=2, ensure_ascii=False)
    print(json.dumps(r, indent=2, ensure_ascii=False))
