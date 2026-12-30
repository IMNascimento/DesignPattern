import assert from "node:assert/strict";
import { Customer, FakeMailer, MemoryRepo, OrderA, OrderB, OrderService, Pricing, reportRowA, shippingLabelA } from "./pedidos.ts";

const v1 = new Customer("Ana", { street: "R1", city: "Santos", state: "SP" });
const v2 = new Customer("Ana", { street: "R1", locality: "Santos", state: "SP" });

assert.equal(shippingLabelA(new OrderA(v1, 1000)), "Ana, Santos/SP");
// depois da mudança no modelo, os consumidores de A leem `city` e recebem undefined
assert.equal(shippingLabelA(new OrderA(v2, 1000)), "Ana, undefined/SP");
assert.equal(reportRowA(new OrderA(v2, 1000)), "undefined;1000");
// B absorve a mudança em um lugar
assert.equal(new OrderB(v2, 1000).shippingLabel(), "Ana, Santos/SP");
assert.equal(new OrderB(v2, 1000).reportRow(), "Santos;1000");

const repo = new MemoryRepo();
const mail = new FakeMailer();
assert.equal(new OrderService(new Pricing(10), repo, mail).place(1, "ana@x", 2, 500), 1100);
assert.equal(repo.load(1), 1100);
assert.deepEqual(mail.sent, [["ana@x", "Pedido 1: 1100"]]);
console.log("OK");
