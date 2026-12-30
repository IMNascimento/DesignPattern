import assert from "node:assert/strict";
import { ConcurrentModification, DomainError, Order, OrderRepository, toBillingAccount } from "./dominio.ts";

const o = new Order(1);
o.addItem("A", 2, 500);
o.addItem("A", 1, 500);
assert.equal(o.items.length, 1);
assert.equal(o.total, 1500);
assert.throws(() => o.addItem("B", 0, 1), DomainError);
assert.throws(() => o.addItem("C", 1, 2_000_000), DomainError);
// a cópia devolvida não fura o teto
(o.items[0] as { qty: number }).qty = 1e9;
assert.equal(o.total, 1500);
o.place();
assert.deepEqual(o.events, [{ orderId: 1, totalCents: 1500 }]);
assert.throws(() => o.addItem("D", 1, 1), DomainError);

// sem bloqueio: a gravação de B apaga o item de A; com bloqueio, o conflito é detectado
for (const [optimistic, expected] of [[false, ["Y"]], [true, "conflict"]] as const) {
  const repo = new OrderRepository(optimistic);
  repo.create(10);
  const a = repo.load(10);
  const b = repo.load(10);
  a.addItem("X", 1, 100);
  repo.save(a);
  b.addItem("Y", 1, 100);
  if (optimistic) {
    assert.throws(() => repo.save(b), ConcurrentModification);
    assert.deepEqual(repo.load(10).items.map((i) => i.sku), ["X"]);
  } else {
    repo.save(b);
    assert.deepEqual(repo.load(10).items.map((i) => i.sku), expected);
  }
}
assert.deepEqual(toBillingAccount({ id: 7, displayName: "Ana S.", segment: "enterprise" }, "123"), { payerId: 7, taxId: "123", dueDay: 5 });
console.log("OK");
