import assert from "node:assert/strict";
import { CircuitBreaker, CircuitOpen, FixedWindow, HashByKey, LeastConnections, PaymentApi, RoundRobin, SlidingWindowLog, TokenBucket, fnv1a } from "./protecao.ts";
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


// rate limiting: 200 pedidos entre 0,9 s e 1,1 s com limite de 100 por segundo
const burst = Array.from({ length: 200 }, (_, i) => 0.9 + i / 1000);
const accepted = (lim: { allow(now: number): boolean }) => burst.filter((t) => lim.allow(t)).length;
assert.equal(accepted(new FixedWindow(100)), 200); // a borda da janela fixa deixa passar 2x o limite
assert.equal(accepted(new SlidingWindowLog(100)), 100);
const tb = accepted(new TokenBucket(100, 100));
assert.ok(tb >= 100 && tb <= 121, `balde aceitou ${tb}`);
const b1 = new TokenBucket(10, 1);
assert.ok(b1.allow(0) && !b1.allow(0.05) && b1.allow(0.1));

// circuit breaker
const breaker = new CircuitBreaker(3, 5);
let down = true;
const svc = async () => { if (down) throw new Error("x"); return "ok"; };
for (let i = 0; i < 3; i++) await breaker.call(svc, 0).catch(() => undefined);
assert.equal(breaker.state, "open");
await assert.rejects(breaker.call(svc, 1), CircuitOpen);
await breaker.call(svc, 5).catch(() => undefined); // sonda que falha
assert.equal(breaker.state, "open");
down = false;
await assert.rejects(breaker.call(svc, 6), CircuitOpen);
assert.equal(await breaker.call(svc, 10), "ok");
assert.equal(breaker.state, "closed");

// idempotência
const api = new PaymentApi();
const [s1, r1] = await api.charge({ cliente: "a", valor: 5 }, "k1");
const [s2, r2] = await api.charge({ cliente: "a", valor: 5 }, "k1");
assert.deepEqual([s1, s2], [200, 200]);
assert.deepEqual(r1, r2);
assert.equal(api.charges.length, 1);
assert.equal((await api.charge({ cliente: "a", valor: 6 }, "k1"))[0], 422);
const api2 = new PaymentApi();
const sts = await Promise.all(Array.from({ length: 8 }, () => api2.charge({ cliente: "z", valor: 1 }, "kk")));
assert.equal(api2.charges.length, 1); // 8 chamadas simultâneas, uma cobrança
assert.ok(sts.every(([s]) => s === 200 || s === 409));
const api3 = new PaymentApi();
await api3.charge({ cliente: "a", valor: 1 });
await api3.charge({ cliente: "a", valor: 1 });
assert.equal(api3.charges.length, 2); // sem chave, cada chamada cobra

// balanceadores: 4 servidores, o último atende 4x mais devagar (tempo em passos)
function simulate(mk: () => { pick(k: string): number; start(i: number): void; finish(i: number): void }): number[] {
  const bal = mk();
  const speed = [1, 1, 1, 4];
  const busyUntil = [0, 0, 0, 0];
  const done: Array<[number, number]> = [];
  const hits = [0, 0, 0, 0];
  for (let t = 0; t < 400; t++) {
    for (let k = done.length - 1; k >= 0; k--) if (done[k]![0] <= t) { bal.finish(done[k]![1]); done.splice(k, 1); }
    const i = bal.pick(`u${t}`);
    bal.start(i);
    busyUntil[i] = Math.max(busyUntil[i]!, t) + speed[i]!;
    done.push([busyUntil[i]!, i]);
    hits[i]!++;
  }
  return hits;
}
const rr = simulate(() => new RoundRobin(4));
const lc = simulate(() => new LeastConnections(4));
assert.deepEqual(rr, [100, 100, 100, 100]);
assert.ok(lc[3]! < 60, `menos conexões deu ${lc[3]} ao servidor lento`);
assert.equal(new HashByKey(4).pick("user-1"), fnv1a("user-1") % 4);
console.log("OK");
