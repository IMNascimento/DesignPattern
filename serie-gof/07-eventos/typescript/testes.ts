import assert from "node:assert/strict";
import { ChatRoom, RobustSubject, SafeSubject, Subject, User, WeakSubject } from "./eventos.ts";

// Observer: ordem, falha isolada, remoção durante o aviso
const s = new Subject<string>();
const log: string[] = [];
s.attach((e) => log.push(`a:${e}`));
s.attach((e) => log.push(`b:${e}`));
s.notify("pago");
assert.deepEqual(log, ["a:pago", "b:pago"]);

const naive = new Subject<string>();
const seen1: string[] = [];
naive.attach(() => seen1.push("a"));
naive.attach(() => { throw new Error("boom"); });
naive.attach(() => seen1.push("c"));
assert.throws(() => naive.notify("x"));
assert.deepEqual(seen1, ["a"]);

const robust = new RobustSubject<string>();
const seen2: string[] = [];
robust.attach(() => seen2.push("a"));
robust.attach(() => { throw new Error("boom"); });
robust.attach(() => seen2.push("c"));
const errors = robust.notifyRobust("x");
assert.deepEqual(seen2, ["a", "c"]);
assert.equal(errors.length, 1);

for (const [Cls, expected] of [[Subject, ["a", "c"]], [SafeSubject, ["a", "b", "c"]]] as const) {
  const sub = new Cls<string>();
  const out: string[] = [];
  const a = () => { out.push("a"); sub.detach(a); };
  sub.attach(a);
  sub.attach(() => out.push("b"));
  sub.attach(() => out.push("c"));
  sub.notify("x");
  assert.deepEqual(out, expected);
}

// Cancelar pela função devolvida
const sub2 = new Subject<string>();
const out2: string[] = [];
const off = sub2.attach((e) => out2.push(e));
sub2.notify("1");
off();
sub2.notify("2");
assert.deepEqual(out2, ["1"]);

// Observador fraco entrega enquanto vivo
const weak = new WeakSubject();
const listener = { seen: [] as string[], onEvent(e: string) { this.seen.push(e); } };
weak.attach(listener);
assert.equal(weak.notify("pago"), 1);
assert.deepEqual(listener.seen, ["pago"]);

// Mediator: os usuários só conhecem a sala; a sala aplica as regras
const room = new ChatRoom();
const [ana, bia, caio] = [new User("ana"), new User("bia"), new User("caio")] as [User, User, User];
for (const u of [ana, bia, caio]) room.join(u);
assert.equal(ana.say("oi"), 2);
assert.deepEqual(bia.inbox, [["ana", "oi"]]);
assert.equal(ana.say("só você", "bia"), 1);
assert.deepEqual(caio.inbox, [["ana", "oi"]]);
room.muted.add("ana");
assert.equal(ana.say("de novo"), 0);
console.log("ok: todos os testes de TypeScript passaram");
