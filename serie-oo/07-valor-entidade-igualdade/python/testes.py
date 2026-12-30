import dataclasses, sys
import dinheiro as d

# valor: igualdade por conteúdo, hashable, imutável
a, b = d.Money(1000), d.Money(1000)
assert a == b and a is not b and hash(a) == hash(b) and len({a, b}) == 1
assert d.Money(1000) != d.Money(1000, "USD")
try:
    a.cents = 5
    raise SystemExit("deveria ser imutável")
except dataclasses.FrozenInstanceError:
    pass
assert (a + b).cents == 2000 and a.times(3).cents == 3000 and a.with_cents(5) == d.Money(5) and a.cents == 1000
try:
    a + d.Money(1, "USD"); raise SystemExit("deveria falhar")
except d.CurrencyMismatch:
    pass
for bad in (1.5, True):
    try:
        d.Money(bad); raise SystemExit("deveria falhar")
    except TypeError:
        pass
try:
    a + 1; raise SystemExit("deveria falhar")
except TypeError:
    pass

# float para dinheiro
acc = 0.0
for _ in range(10):
    acc += 0.1
assert acc != 1.0 and 0.1 + 0.2 != 0.3   # (a partir do 3.12, sum() compensa o erro: o laço mostra o problema)
assert sum(d.Money(10, "BRL").cents for _ in range(10)) == 100

# valor mutável: três jeitos de errar
try:
    {d.MutableMoney(1)}; raise SystemExit("deveria ser unhashable")
except TypeError:
    pass
m = d.FieldHashMoney(1); s = {m}
assert m in s
m.cents = 2
assert m not in s and len(s) == 1                     # está no set, mas ninguém acha
x, y = d.InconsistentMoney(1), d.InconsistentMoney(1)
assert x == y and len({x, y}) == 2                    # iguais e duplicados
try:
    {d.EqOnly(1)}; raise SystemExit("deveria ser unhashable")
except TypeError:
    pass

# entidade: igual pela identidade, mesmo com estado diferente
o1, o2 = d.Order(7), d.Order(7, status="paid")
o1.add(d.Money(500)); o1.add(d.Money(250))
assert o1 == o2 and len({o1, o2}) == 1 and o1 != d.Order(8)
assert o1.total() == d.Money(750) and d.Order(9).total() == d.Money(0)
o1.status = "shipped"
assert o1 in {o2}                                     # mudar o estado não muda a identidade

# hash consistente com tipos numéricos do Python
from decimal import Decimal
from fractions import Fraction
assert hash(Decimal("1.0")) == hash(1) == hash(1.0) == hash(Fraction(1))
assert Decimal("0.1") + Decimal("0.2") == Decimal("0.3")
print("OK")
