import sqlite3
import pagamentos as p

def raises(exc, fn, *a):
    try:
        fn(*a)
    except exc:
        return True
    return False

# ABC não instancia sem implementar o método abstrato
class Incomplete(p.GatewayABC):
    pass
assert raises(TypeError, Incomplete)

# Checkout funciona com qualquer implementação do contrato
for g in (p.FakeGateway(), p.StructuralGateway()):
    assert p.Checkout(g).pay(100, "tok").startswith("rcpt")
assert raises(p.PaymentDeclined, p.Checkout(p.DecliningGateway()).pay, 100, "tok")
assert raises(ValueError, p.Checkout(p.FakeGateway()).pay, 0, "tok")

# nominal x estrutural
assert isinstance(p.FakeGateway(), p.GatewayABC)
assert not isinstance(p.StructuralGateway(), p.GatewayABC)       # não herda
assert isinstance(p.StructuralGateway(), p.GatewayRuntime)       # tem o método
assert not isinstance(p.NoChargeMethod(), p.GatewayRuntime)

# camadas só delegam: mesmo resultado
assert p.Checkout(p.stack(p.FakeGateway(), 5)).pay(1, "t") == "rcpt-1"

# vazamento de erro: a implementação "vazada" quebra o chamador idempotente
for repo in (p.MemoryRepo(), p.SqliteRepo()):
    assert p.place_order(repo, "o1", 10) is True
    assert p.place_order(repo, "o1", 10) is False
leaky = p.LeakySqliteRepo()
assert p.place_order(leaky, "o1", 10) is True
assert raises(sqlite3.IntegrityError, p.place_order, leaky, "o1", 10)  # o contrato foi violado

# get_many e um a um dão o mesmo resultado
for repo in (p.MemoryRepo(), p.SqliteRepo()):
    for i in range(10):
        repo.add(f"o{i}", i)
    ids = ["o1", "o3", "ox"]
    assert repo.get_many(ids) == p.totals_one_by_one(repo, ids) == {"o1": 1, "o3": 3}
assert raises(p.OrderNotFound, p.MemoryRepo().get, "x")
print("OK")
