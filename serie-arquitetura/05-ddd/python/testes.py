import dominio as d

# invariantes do agregado
o = d.Order(1)
o.add_item("A", 2, 500)
o.add_item("A", 1, 500)
assert len(o.items) == 1 and o.items[0].qty == 3 and o.total == 1500
for bad in (lambda: o.add_item("B", 0, 1), lambda: o.add_item("B", 1, -1), lambda: o.add_item("C", 1, 2_000_000)):
    try:
        bad(); raise SystemExit("deveria falhar")
    except d.DomainError:
        pass
o.place()
assert o.status == "placed" and o.events == [d.OrderPlaced(1, 1500)]
try:
    o.add_item("D", 1, 1); raise SystemExit("deveria falhar")
except d.DomainError:
    pass
try:
    d.Order(2).place(); raise SystemExit("deveria falhar")
except d.DomainError:
    pass
# limite do encapsulamento: a tupla protege a lista, mas o Item devolvido é mutável e fura o teto
o2 = d.Order(3); o2.add_item('A', 1, 100); o2.items[0].qty = 10**9
assert o2.total > d.Order.MAX_TOTAL

# persistência e atualização perdida
db = d.new_db()
repo = d.OrderRepository(db, optimistic=False)
repo.create(10)
a, b = repo.load(10), repo.load(10)          # duas sessões carregam o mesmo pedido
a.add_item("X", 1, 100); repo.save(a)
b.add_item("Y", 1, 100); repo.save(b)         # sem bloqueio: a gravação de B apaga o item de A
assert [i.sku for i in repo.load(10).items] == ["Y"]            # item X perdido

db = d.new_db()
repo = d.OrderRepository(db, optimistic=True)
repo.create(10)
a, b = repo.load(10), repo.load(10)
a.add_item("X", 1, 100); repo.save(a)
b.add_item("Y", 1, 100)
try:
    repo.save(b); raise SystemExit("deveria detectar o conflito")
except d.ConcurrentModification:
    pass
assert [i.sku for i in repo.load(10).items] == ["X"]
b = repo.load(10); b.add_item("Y", 1, 100); repo.save(b)         # recarrega e refaz
assert sorted(i.sku for i in repo.load(10).items) == ["X", "Y"] and repo.load(10).version == 2

# versão sem agregado: mesma regra, fora do modelo
db = d.new_db(); d.OrderRepository(db).create(5)
d.add_item_separate(db, 5, "A", 2, 500); d.add_item_separate(db, 5, "A", 1, 500)
assert db.execute("select qty from order_items where order_id = 5").fetchall() == [(3,)]
try:
    d.add_item_separate(db, 5, "B", 1, 2_000_000); raise SystemExit("deveria falhar")
except d.DomainError:
    pass

# contextos
acc = d.to_billing_account(d.SalesCustomer(7, "Ana S.", "enterprise"), "123")
assert acc == d.BillingAccount(7, "123", 5)
print("OK")
