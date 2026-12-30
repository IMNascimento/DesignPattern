import gc, weakref
import pedidos as p

# ciclo de vida: composição, agregação, associação
ana, bia = p.Customer("ana"), p.Customer("bia")
seg = p.Segment("vip", [ana, bia])
order = p.Order(ana)
item = order.add_item("A", 2, 500)
assert order.total == 1000

w_item, w_ana = weakref.ref(item), weakref.ref(ana)
del item
assert w_item() is not None            # o pedido ainda é dono do item
del order
assert w_item() is None                # composição: sumiu junto com o pedido
del seg
assert w_ana() is not None             # agregação: o cliente continua existindo
w_bia = weakref.ref(bia)
assert w_bia() is not None

# o pedido não encerra o cliente (associação)
o2 = p.Order(ana)
del o2
assert w_ana() is not None

# o chamador não altera os itens por fora
o3 = p.Order(ana)
o3.add_item("A", 1, 10)
try:
    o3.items[0:0] = []  # tuple: não existe atribuição de fatia
except TypeError:
    pass
assert len(o3.items) == 1 and isinstance(o3.items, tuple)

# aliasing: a lista do chamador vaza para o agregado
lst = [ana]
good, bad = p.Segment("a", lst), p.AliasedSegment("b", lst)
lst.append(bia)
assert len(good.customers) == 1
assert len(bad.customers) == 2          # mudou sem passar por add()

# ciclo forte só some com o coletor; fraco some na hora
gc.disable()
try:
    s = p.StrongOrder(); s.add("x"); ws = weakref.ref(s); del s
    assert ws() is not None             # refcount não chega a zero: ciclo
    gc.collect()
    assert ws() is None
    w = p.WeakOrder(); wi = w.add("x"); ww = weakref.ref(w); del w
    assert ww() is None                 # liberado sem coletor
    assert wi.order is None             # o filho percebe que o pai foi embora
finally:
    gc.enable()
try:
    p.LineItem("A", 0, 10)
    raise SystemExit("deveria falhar")
except ValueError:
    pass
print("OK")
