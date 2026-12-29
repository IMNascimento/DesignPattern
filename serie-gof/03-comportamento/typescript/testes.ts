import assert from "node:assert/strict";
import {
  Checkout, CsvImporter, ExpressShipping, IllegalTransition, JsonImporter, Order, PickupShipping, StandardShipping,
  TableOrder, shippingFuncs,
} from "./pedidos.ts";

// Strategy
assert.equal(new StandardShipping().cost(1, 10), shippingFuncs.standard!(1, 10));
assert.equal(new ExpressShipping().cost(7.5, 800), shippingFuncs.express!(7.5, 800));
const c = new Checkout(new StandardShipping());
const base = c.total(100, 2, 100);
c.shipping = new PickupShipping();
assert.equal(c.total(100, 2, 100), 100);
assert.ok(100 < base);

// State
const o = new Order();
assert.equal(o.status, "pendente");
o.pay(); o.ship(); o.deliver();
assert.equal(o.status, "entregue");
assert.throws(() => o.cancel(), IllegalTransition);

// As duas implementações concordam em sequências aleatórias
let seed = 7;
const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const events = ["pay", "ship", "deliver", "cancel"] as const;
for (let i = 0; i < 300; i++) {
  const a = new Order();
  const b = new TableOrder();
  for (let k = 0; k < 8; k++) {
    const ev = events[Math.floor(rnd() * events.length)]!;
    let ra = "ok", rb = "ok";
    try { a[ev](); } catch (e) { assert.ok(e instanceof IllegalTransition); ra = "erro"; }
    try { b.apply(ev); } catch (e) { assert.ok(e instanceof IllegalTransition); rb = "erro"; }
    assert.deepEqual([ra, a.status], [rb, b.status]);
  }
}

// Template Method
const csv = new CsvImporter();
const r1 = csv.run("id,total\n1,10.5\n,3\n2,-1\n3,4");
assert.deepEqual(r1, { read: 4, valid: 2, saved: 2 });
assert.deepEqual(csv.store.map((i) => i.id), ["1", "3"]);
const js = new JsonImporter();
const r2 = js.run('[{"id": 1, "total": 5}, {"id": 2, "total": 7, "currency": "USD"}]');
assert.deepEqual([r2.read, r2.valid], [2, 1]);
console.log("ok: todos os testes de TypeScript passaram");
