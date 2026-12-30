import assert from "node:assert/strict";
import { hookCalls, BagV1, BagV2, CountingBagByComposition, LoggedMap, Stack, StackByInheritance, countingByInheritance } from "./reuso.ts";

const c1 = new (countingByInheritance(BagV1))();
c1.addAll([1, 2, 3]);
const c2 = new (countingByInheritance(BagV2))();
c2.addAll([1, 2, 3]);
assert.equal(c1.added, 3);
assert.equal(c2.added, 6); // quebrou sem a interface pública mudar

for (const B of [BagV1, BagV2]) {
  const w = new CountingBagByComposition(new B());
  w.addAll([1, 2, 3]);
  w.add(4);
  assert.equal(w.added, 4);
  assert.equal(w.size, 4);
}

// Map: o construtor chama o set sobrescrito (diferente do dict do Python)
const m = new LoggedMap<string, number>([["a", 1], ["b", 2]]);
m.set("c", 3);
assert.equal(hookCalls.total, 3); // o gancho rodou 3 vezes, 2 delas dentro do construtor
assert.equal(m.writes, 1); // mas o campo da subclasse só viu a última: o inicializador zerou as outras

const s = new StackByInheritance<number>();
s.push2(1);
s.push2(2);
s.unshift(99); // herdado de Array: fura a regra LIFO
assert.equal(s.pop(), 2);
assert.equal(s.pop(), 1);
assert.equal(s.pop(), 99);
const t = new Stack<number>();
t.push(1);
assert.ok(!("unshift" in t));
assert.equal(t.peek(), 1);
console.log("OK");
