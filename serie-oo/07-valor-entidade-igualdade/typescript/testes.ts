import assert from "node:assert/strict";
import { CurrencyMismatch, Money, Order } from "./dinheiro.ts";

const a = new Money(1000);
const b = new Money(1000);

// === compara referência: dois valores iguais não são ===
assert.ok(a !== b);
assert.ok(a.equals(b));
assert.ok(!a.equals(new Money(1000, "USD")));

// Set e Map usam identidade para objetos: o valor "duplica"
assert.equal(new Set([a, b]).size, 2);
assert.equal(new Set([a.key(), b.key()]).size, 1); // com chave estável, não

const m = new Map<Money, string>([[a, "x"]]);
assert.equal(m.get(b), undefined); // a busca por valor falha
assert.equal(new Map([[a.key(), "x"]]).get(b.key()), "x");

// imutabilidade em execução
assert.throws(() => {
  (a as { cents: number }).cents = 5;
}, TypeError);
assert.equal(a.cents, 1000);

assert.equal(a.plus(b).cents, 2000);
assert.throws(() => a.plus(new Money(1, "USD")), CurrencyMismatch);
assert.throws(() => new Money(1.5), TypeError);

// float para dinheiro
assert.notEqual(0.1 + 0.2, 0.3);

const o1 = new Order(7);
const o2 = new Order(7, "paid");
o1.add(new Money(500));
o1.add(new Money(250));
assert.ok(o1.equals(o2) && !o1.equals(new Order(8)));
assert.equal(o1.total().cents, 750);
console.log("OK");
