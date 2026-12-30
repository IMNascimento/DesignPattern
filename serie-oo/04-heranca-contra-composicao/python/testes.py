import reuso as r

# 1. classe base frágil: a subclasse funcionava na V1 e passa a contar errado na V2
for base, esperado in ((r.BagV1, 3), (r.BagV2, 3)):
    c = r.counting_by_inheritance(base)()
    c.add_all([1, 2, 3])
    print(base.__name__, "herança conta", c.added)
c1 = r.counting_by_inheritance(r.BagV1)(); c1.add_all([1, 2, 3])
c2 = r.counting_by_inheritance(r.BagV2)(); c2.add_all([1, 2, 3])
assert c1.added == 3
assert c2.added == 6            # quebrou sem a interface pública mudar
for base in (r.BagV1, r.BagV2):
    w = r.CountingBagByComposition(base()); w.add_all([1, 2, 3]); w.add(4)
    assert w.added == 4 and len(w) == 4   # estável nas duas versões

# 2. tipo embutido: a escrita por outros caminhos não passa pelo __setitem__
d = r.LoggedDict(a=1)
d["b"] = 2
d.update(c=3)
d.setdefault("e", 5)
assert d.writes == 1 and len(d) == 4
u = r.LoggedUserDict(a=1)
u["b"] = 2
u.update(c=3)
u.setdefault("e", 5)
assert u.writes == 4 and len(u) == 4

# 3. a pilha herdada deixa furar a regra LIFO
s = r.StackByInheritance()
s.push(1); s.push(2)
s.insert(0, 99)                 # herdado de list: viola a ideia de pilha
assert s.pop_top() == 2 and s.pop_top() == 1 and s.pop_top() == 99
t = r.Stack(); t.push(1); t.push(2)
assert not hasattr(t, "insert") and t.peek() == 2 and t.pop() == 2

# 4. cadeias retornam o mesmo número de níveis
assert r.make_chain(5).work() == 6
assert r.wrap_chain(5).work() == 6
assert r.inherited_only(5).work() == 1
print("OK")
