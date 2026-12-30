import assert from "node:assert/strict";
import { Broker, ChatServer, Crash, DurableWorkflow, JobStore, TicketDb, buyAtomic, buyNaive, buyOptimistic } from "./padroes.ts";

// fila de jobs
let st = new JobStore(3, 10, 1);
const id = st.submit("x", "k1");
assert.equal(st.submit("x", "k1"), id);
assert.ok(st.claim(0));
assert.equal(st.claim(5), undefined);
assert.equal(st.claim(11)?.[0], id);
assert.equal(st.status(id).attempts, 2);
st = new JobStore(3, 10, 1);
const j = st.submit("bad");
st.claim(0); assert.equal(st.fail(j, 0), "pending");
assert.equal(st.claim(0.5), undefined);          // recuo de 1 s
st.claim(1.0); assert.equal(st.fail(j, 1.0), "pending");
assert.equal(st.claim(2.5), undefined);          // recuo de 2 s
st.claim(3.0); assert.equal(st.fail(j, 3.0), "dead");

// contenção: 8 compradores simultâneos disputando 3 ingressos
async function run(buy: (db: TicketDb) => Promise<boolean>, stock: number, buyers: number, attempts: number) {
  const db = new TicketDb(stock);
  let sold = 0;
  await Promise.all(Array.from({ length: buyers }, async () => { for (let i = 0; i < attempts; i++) if (await buy(db)) sold++; }));
  return { sold, db };
}
const naive = await run((db) => buyNaive(db), 3, 8, 3);
assert.ok(naive.sold > 3, `naive vendeu ${naive.sold}`);
const retries = { n: 0 };
const opt = await run((db) => buyOptimistic(db, retries), 3, 8, 3);
assert.equal(opt.sold, 3);
assert.equal(opt.db.stock, 0);
assert.ok(retries.n > 0);
const atomic = await run(async (db) => buyAtomic(db), 3, 8, 3);
assert.equal(atomic.sold, 3);

// workflow durável
const calls: string[] = [];
const wf = new DurableWorkflow([
  ["cobrar", (s) => (calls.push("cobrar"), { ...s, pago: true })],
  ["reservar", (s) => (calls.push("reservar"), { ...s, reservado: true })],
  ["enviar", (s) => (calls.push("enviar"), { ...s, enviado: true })],
]);
wf.start("p1", { id: 1 });
assert.throws(() => wf.run("p1", 1), Crash);
assert.deepEqual(calls, ["cobrar", "reservar"]);
wf.run("p1");
assert.deepEqual(calls, ["cobrar", "reservar", "enviar"]);
wf.run("p1");
assert.equal(calls.length, 3);

// pub/sub
const a = new ChatServer();
const ia = a.connect("ana");
new ChatServer().send("oi");
assert.deepEqual(ia, []);
const br = new Broker();
const a2 = new ChatServer(br);
const b2 = new ChatServer(br);
const ia2 = a2.connect("ana");
b2.send("oi");
assert.deepEqual(ia2, ["oi"]);
console.log("OK");
