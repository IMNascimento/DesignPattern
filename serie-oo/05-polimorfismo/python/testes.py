import notificacoes as n

# subtipo
ns = [n.EmailNotifier(), n.SmsNotifier(), n.PushNotifier()]
assert n.broadcast(ns, "ana", "oi") == ["email-1", "sms-1", "push-1"]

# teste de contrato: implementações boas passam, as que violam Liskov são pegas
for ok in (n.EmailNotifier, n.SmsNotifier, n.PushNotifier):
    assert n.check_contract(ok) == [], ok
assert n.check_contract(n.StrictSms) == ["recusou texto válido de 161 caracteres", "recusou texto válido de 1000 caracteres"]
bad = n.check_contract(n.SilentNotifier)
assert len(bad) == 4 and all("não devolveu id" in b for b in bad)

# quem usa o contrato quebra com o subtipo ruim
try:
    n.broadcast([n.EmailNotifier(), n.StrictSms()], "ana", "x" * 300)
    raise SystemExit("deveria ter quebrado")
except ValueError:
    pass

# paramétrico
assert n.Box(3).map(lambda v: v + 1).get() == 4
assert n.first(["a", "b"]) == "a" and n.first((1, 2)) == 1

# ad hoc
assert (n.Money(1) + n.Money(2)).cents == 3
assert sum([n.Money(1), n.Money(2), n.Money(3)]).cents == 6
try:
    n.Money(1) + 1
    raise SystemExit("deveria falhar")
except TypeError:
    pass
assert n.describe(3) == n.describe_ifs(3) == "inteiro 3"
assert n.describe("abc") == n.describe_ifs("abc") == "texto de 3 letras"
assert n.describe([1]) == n.describe_ifs([1]) == "lista de 1 itens"
assert n.describe(1.5) == n.describe_ifs(1.5) == "objeto float"
assert n.describe(True) == "inteiro True"   # bool é subtipo de int: singledispatch segue a herança
assert n.describe_ifs(True) == "inteiro True"   # a cadeia de isinstance também segue a herança
assert [n.kind(x) for x in (1, "a", [1], 2.0)] == [n.kind_ifs(x) for x in (1, "a", [1], 2.0)] == ["int", "str", "list", "other"]
print("OK")
