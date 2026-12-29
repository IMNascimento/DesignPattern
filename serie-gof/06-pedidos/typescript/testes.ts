import assert from "node:assert/strict";
import {
  CommandHistory, DeleteLine, Document, InsertLine, Macro, RateLimitHandler, ReplaceLine, SnapshotHistory,
  authMw, buildMiddleware, classicChain, finalView, rateMw, validationMw, type Request,
} from "./pedidos.ts";

const req = (o: Partial<Request> = {}): Request => ({ ip: "1.1.1.1", user: "ana", body: "oi", ...o });

// Chain: três estilos concordam em entradas aleatórias
let seed = 3;
const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const pick = <T,>(xs: T[]): T => xs[Math.floor(rnd() * xs.length)]!;
const classic = classicChain(3);
const mw = buildMiddleware([authMw, rateMw(3), validationMw], finalView);
for (let i = 0; i < 500; i++) {
  const r = req({ ip: pick(["1.1.1.1", "2.2.2.2"]), user: pick(["ana", null]), body: pick(["oi", " ", ""]) });
  assert.deepEqual(classic.handle(r), mw(r));
}

// A cadeia para na primeira reprovação, e a ordem muda a resposta
const h = classicChain(1);
h.handle(req({ user: null }));
const rate = (h as unknown as { next: RateLimitHandler }).next;
assert.equal(rate.seen.size, 0);
const a = buildMiddleware([authMw, validationMw], finalView)(req({ user: null, body: "" }));
const b = buildMiddleware([validationMw, authMw], finalView)(req({ user: null, body: "" }));
assert.deepEqual([a.status, b.status], [401, 422]);

// Command: do, undo, redo e macro
const doc = new Document(["a", "b", "c"]);
const hist = new CommandHistory(doc);
hist.execute(new InsertLine(1, "x"));
hist.execute(new ReplaceLine(0, "A"));
hist.execute(new DeleteLine(3));
assert.deepEqual(doc.lines, ["A", "x", "b"]);
hist.undo(); hist.undo(); hist.undo();
assert.deepEqual(doc.lines, ["a", "b", "c"]);
assert.equal(hist.undo(), false);
hist.redo(); hist.redo(); hist.redo();
assert.deepEqual(doc.lines, ["A", "x", "b"]);
const d2 = new Document(["a"]);
const h2 = new CommandHistory(d2);
h2.execute(new Macro([new InsertLine(1, "b"), new InsertLine(2, "c"), new ReplaceLine(0, "A")]));
h2.undo();
assert.deepEqual(d2.lines, ["a"]);

// Memento e Command concordam em edições aleatórias
for (let round = 0; round < 40; round++) {
  const base = Array.from({ length: Math.floor(rnd() * 6) }, (_, i) => `line${i}`);
  const x = new Document(base), y = new Document(base);
  const hx = new CommandHistory(x), hy = new SnapshotHistory(y);
  for (let k = 0; k < 30; k++) {
    const n = x.lines.length;
    const kind = n ? pick(["ins", "del", "rep"]) : "ins";
    const text = `t${Math.floor(rnd() * 999)}`;
    const i = kind === "ins" ? Math.floor(rnd() * (n + 1)) : Math.floor(rnd() * Math.max(n, 1));
    if (kind === "ins") { hx.execute(new InsertLine(i, text)); hy.execute((d) => { d.lines.splice(i, 0, text); }); }
    if (kind === "del") { hx.execute(new DeleteLine(i)); hy.execute((d) => { d.lines.splice(i, 1); }); }
    if (kind === "rep") { hx.execute(new ReplaceLine(i, text)); hy.execute((d) => { d.lines[i] = text; }); }
    assert.deepEqual(x.lines, y.lines);
    if (rnd() < 0.3) { assert.equal(hx.undo(), hy.undo()); assert.deepEqual(x.lines, y.lines); }
    if (rnd() < 0.15) { assert.equal(hx.redo(), hy.redo()); assert.deepEqual(x.lines, y.lines); }
  }
}
console.log("ok: todos os testes de TypeScript passaram");
