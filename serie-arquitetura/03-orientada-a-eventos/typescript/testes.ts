import assert from "node:assert/strict";
import { Broker, Crash, Db, StatusProjection, consume, handleEmail, placeDualWrite, relay } from "./eventos.ts";

// escrita dupla perde o evento
let db = new Db();
let br = new Broker();
assert.throws(() => placeDualWrite(db, br, 1, true), Crash);
assert.equal(db.orders.size, 1);
assert.equal(br.published, 0);

// outbox: pedido e evento juntos; pedido duplicado não deixa evento órfão
db = new Db();
br = new Broker();
db.placeWithOutbox(1);
assert.throws(() => db.placeWithOutbox(1));
assert.equal(db.outbox.length, 1);

// cair entre publicar e marcar: o evento sai duas vezes
db = new Db();
br = new Broker();
db.placeWithOutbox(7);
assert.throws(() => relay(db, br, true), Crash);
relay(db, br);
assert.equal(br.published, 2);

// sem idempotência: 2 e-mails; com: 1
for (const [dedup, expected] of [[false, 2], [true, 1]] as const) {
  const d = new Db();
  const b = new Broker();
  d.placeWithOutbox(7);
  assert.throws(() => relay(d, b, true), Crash);
  relay(d, b);
  while (consume(d, b, (x, ev) => handleEmail(x, ev, dedup)));
  assert.equal(d.emails.get(7), expected);
}

// mensagem venenosa vai para a DLQ depois de 3 tentativas
br = new Broker(3);
br.publish({ type: "X", orderId: 1 });
let n = 0;
while (consume(db, br, () => { throw new Error("bad"); })) n++;
assert.equal(n, 3);
assert.equal(br.dlq.length, 1);

// fora de ordem
const evs = [{ type: "S", orderId: 1, version: 2, status: "cancelled" }, { type: "S", orderId: 1, version: 1, status: "placed" }];
const naive = new StatusProjection(false);
const safe = new StatusProjection(true);
for (const ev of evs) { naive.apply(ev); safe.apply(ev); }
assert.equal(naive.status.get(1), "placed");
assert.equal(safe.status.get(1), "cancelled");
console.log("OK");
