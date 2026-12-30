import assert from "node:assert/strict";
import { Db, OrderService, Repo, ordersA, ordersB } from "./pedidos.ts";

function make(nOrders: number): Db {
  const orders = Array.from({ length: nOrders }, (_, i) => ({ id: i + 1, customerId: 1, number: i }));
  const items = orders.flatMap((o) => [1, 2, 3].map((k) => ({ orderId: o.id, qty: k, unitCents: 100 * k })));
  return new Db(orders, items, new Map([[1, "Ana"]]));
}

const a = make(10);
const htmlA = ordersA(a, 1);
const qA = a.queries;
const b = make(10);
const htmlB = ordersB(new OrderService(new Repo(b)), 1);
assert.equal(htmlA, htmlB);
assert.ok(htmlA.includes("<li>#0: 1400</li>"));
assert.equal(qA, 1 + 1 + 10); // N+1
assert.equal(b.queries, 3);
console.log("OK");
