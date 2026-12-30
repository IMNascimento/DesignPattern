import assert from "node:assert/strict";
import { Inventory, Payment, Refused, Unavailable, checkoutNaive, checkoutSaga, reserveWithRetry } from "./servicos.ts";

// 1) o segundo serviço recusa depois de o primeiro já ter cobrado
let pay = new Payment();
let inv = new Inventory({ A: 5 });
await assert.rejects(() => checkoutNaive(pay, inv, 1, "A", 99, 500), Refused);
assert.equal(pay.net(1), 500); // cobrado e sem reserva
assert.equal(await inv.status(1), "none");

// 2) a saga estorna
pay = new Payment();
inv = new Inventory({ A: 5 });
const pending: Array<[string, number]> = [];
assert.equal(await checkoutSaga(pay, inv, 2, "A", 99, 700, pending), "refused");
assert.equal(pay.net(2), 0);

// 3) cai depois de agir: o efeito existe e o chamador não sabe
inv = new Inventory({ A: 10 });
inv.fault = "crash_after";
await assert.rejects(() => inv.reserve(3, "A", 1), Unavailable);
assert.equal(inv.reserveEffects, 1);

// 4) retry sem chave baixa o estoque 3 vezes; com chave, 1
inv = new Inventory({ A: 10 });
inv.fault = "crash_after";
await assert.rejects(() => reserveWithRetry(inv, 4, "A", 1, undefined, 3), Unavailable);
assert.equal(inv.reserveEffects, 3);
inv = new Inventory({ A: 10 });
inv.fault = "crash_after";
await assert.rejects(() => reserveWithRetry(inv, 5, "A", 1, "reserve-5", 3), Unavailable);
assert.equal(inv.reserveEffects, 1);

// 5) a saga pergunta o status e conclui; se nem isso responde, vai para a fila de reconciliação
pay = new Payment();
inv = new Inventory({ A: 10 });
inv.fault = "crash_after";
inv.faultMethods = new Set(["reserve"]);
assert.equal(await checkoutSaga(pay, inv, 6, "A", 1, 300, pending), "ok");
assert.equal(pay.net(6), 300);
inv = new Inventory({ A: 10 });
inv.fault = "crash_after";
inv.faultMethods = null;
assert.equal(await checkoutSaga(new Payment(), inv, 7, "A", 1, 300, pending), "pending");
assert.deepEqual(pending, [["unknown", 7]]);
console.log("OK");
