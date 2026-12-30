import assert from "node:assert/strict";
import { AliasedSegment, CyclicOrder, Customer, Order, Segment } from "./pedidos.ts";

const ana = new Customer("ana");
const bia = new Customer("bia");
const o = new Order(ana);
o.addItem("A", 2, 500);
assert.equal(o.total, 1000);
assert.throws(() => o.addItem("B", 0, 10), RangeError);

// aliasing: a lista do chamador vaza para o agregado
const lst = [ana];
const good = new Segment("a", lst);
const bad = new AliasedSegment("b", lst);
lst.push(bia);
assert.equal(good.customers.length, 1);
assert.equal(bad.customers.length, 2);

// o chamador não altera os itens por fora
(o.items as unknown as unknown[]).push("x");
assert.equal(o.items.length, 1);

// ciclo pai <-> filho é coletado (precisa de: node --expose-gc)
const gc = (globalThis as { gc?: () => void }).gc;
if (gc) {
  let ref: WeakRef<CyclicOrder>;
  (() => {
    const c = new CyclicOrder();
    c.add();
    ref = new WeakRef(c);
  })();
  await new Promise((r) => setTimeout(r, 0));
  gc();
  await new Promise((r) => setTimeout(r, 0));
  gc();
  assert.equal(ref!.deref(), undefined);
  console.log("ciclo coletado");
}
console.log("OK");
