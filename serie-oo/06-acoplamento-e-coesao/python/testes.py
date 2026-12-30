import inspect
import metricas as m
import pedidos as p

# --- métricas: casos pequenos conhecidos
assert m.lcom4_of_source("""
class Coeso:
    def a(self): return self.x
    def b(self): return self.x + 1
""") == {"Coeso": 1}
assert m.lcom4_of_source("""
class Duas:
    def a(self): return self.x
    def b(self): return self.y
""") == {"Duas": 2}
assert m.lcom4_of_source("""
class Chama:
    def a(self): return self.b()
    def b(self): return 1
""") == {"Chama": 1}
assert m.max_chain("a.b.c.d") == 3 and m.max_chain("a.b()") == 1 and m.max_chain("x") == 0 and m.max_chain("self.a.b") == 1

# --- Demeter: a mudança no modelo quebra 3 consumidores em A e 1 método em B
c1 = p.Customer("Ana", p.Address("R1", "Santos", "SP"))
c2 = p.Customer("Ana", p.AddressV2("R1", "Santos", "SP"))
for f in (p.shipping_label_a, p.report_row_a):
    assert f(p.OrderA(c1, 1000))                       # funcionava
broken = 0
for f in (p.shipping_label_a, p.tax_a, p.report_row_a):
    try:
        f(p.OrderA(c2, 1000))
    except AttributeError:
        broken += 1
assert broken == 2                                      # shipping_label_a e report_row_a (tax_a não usa city)
ob = p.OrderB(c2, 1000)
assert ob.shipping_label() == "Ana, Santos/SP" and ob.report_row() == "Santos;1000" and ob.tax_cents() == 180
assert p.Customer("Ana", p.Address("R1", "Santos", "SP")).city() == "Santos"

# --- coesão: a classe deus tem vários grupos de métodos; a de serviço, um
god = m.lcom4_of_source(inspect.getsource(p.GodOrderManager))["GodOrderManager"]
svc = m.lcom4_of_source(inspect.getsource(p.OrderService))["OrderService"]
assert god >= 3 and svc == 1, (god, svc)

# --- dependências injetadas: teste sem patch
repo, mail = p.MemoryRepo(), p.FakeMailer()
svc_obj = p.OrderService(p.Pricing(10), repo, mail)
assert svc_obj.place(1, "ana@x", 2, 500) == 1100
assert repo.load(1) == 1100 and mail.sent == [("ana@x", "Pedido 1: 1100")]
print("OK", god, svc)
