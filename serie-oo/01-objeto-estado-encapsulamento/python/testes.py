import dataclasses, sys, tracemalloc
import contas as c

def raises(exc, fn, *a):
    try:
        fn(*a)
    except exc:
        return True
    return False

# saco: nada protege a regra
b = c.BagAccount("ana")
b.balance = -10**9
b.closed = True
b.history.clear()
assert b.balance == -10**9

# getter/setter sem regra é o mesmo saco
g = c.GetSetAccount("ana")
g.set_balance(-10**9)
assert g.get_balance() == -10**9

# encapsulado: a regra vale
a = c.Account("ana", limit=100)
a.deposit(500)
a.withdraw(550)
assert a.balance == -50
assert raises(c.InsufficientFunds, a.withdraw, 100)   # passaria de -100
assert a.balance == -50                                # falha não altera o estado
assert raises(c.InvalidAmount, a.deposit, -5)
assert raises(c.InvalidAmount, a.deposit, 0)
assert raises(c.InvalidAmount, a.deposit, 1.5)
assert raises(c.InvalidAmount, a.deposit, True)
assert raises(AttributeError, setattr, a, "balance", 999)  # propriedade só de leitura
assert raises(c.InsufficientFunds, a.close)
a.deposit(50)
a.close()
assert raises(c.ClosedAccount, a.deposit, 1)
assert a.history == (500, -550, 50)

# a cópia protege o interno; o convencional _x não
h = a.history
assert isinstance(h, tuple)
a._balance = 10**9   # Python deixa: é convenção, não barreira
assert a.balance == 10**9

# limite inválido
assert raises(c.InvalidAmount, c.Account, "x", -1)

# slots: sem __dict__, sem atributos novos
s = c.SlotsPoint("a", 1, 0, False)
assert not hasattr(s, "__dict__")
assert raises(AttributeError, setattr, s, "extra", 1)
d = c.DictPoint("a", 1, 0, False)
d.extra = 1
assert d.__dict__["extra"] == 1

# frozen
f = c.FrozenPoint("a", 1, 0, False)
assert raises(dataclasses.FrozenInstanceError, setattr, f, "balance", 2)
print("OK")
