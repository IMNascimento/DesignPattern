import assert from "node:assert/strict";
import { BloomFilter, Feed, HashRing, Snowflake, fractionMoved, modNode, readFeed, theoreticalFpr } from "./novos.ts";

// consistent hashing
const keys = Array.from({ length: 5000 }, (_, i) => `k${i}`);
const nodes = Array.from({ length: 8 }, (_, i) => `n${i}`);
const r8 = new HashRing(nodes, 100);
const r9 = new HashRing([...nodes, "n8"], 100);
const movedRing = fractionMoved(keys, (k) => r8.get(k), (k) => r9.get(k));
const movedMod = fractionMoved(keys, (k) => modNode(k, 8), (k) => modNode(k, 9));
assert.ok(movedMod > 0.8 && movedRing < 0.25, `${movedMod} ${movedRing}`);
assert.ok(keys.every((k) => r8.get(k) === r9.get(k) || r9.get(k) === "n8"));
r9.remove("n8");
assert.ok(keys.every((k) => r8.get(k) === r9.get(k)));

// Bloom
const bf = new BloomFilter(2000, 10);
for (let i = 0; i < 2000; i++) bf.add(`p${i}`);
assert.ok(Array.from({ length: 2000 }, (_, i) => bf.has(`p${i}`)).every(Boolean));
const fp = Array.from({ length: 10000 }, (_, i) => bf.has(`a${i}`)).filter(Boolean).length / 10000;
const th = theoreticalFpr(2000, bf.m, bf.k);
assert.ok(fp > 0.2 * th && fp < 3 * th && fp < 0.03, `${fp} ${th}`);

// paginação
const original = new Set(Array.from({ length: 1000 }, (_, i) => i + 1));
const off = readFeed(new Feed(1000), 100, (f) => f.insertNewest(5), false);
const cur = readFeed(new Feed(1000), 100, (f) => f.insertNewest(5), true);
assert.ok(off.length > new Set(off).size);               // offset repete itens
assert.equal(cur.length, new Set(cur).size);              // cursor não repete
assert.ok([...original].every((x) => cur.includes(x)));   // nem perde
const off2 = new Set(readFeed(new Feed(1000), 100, (f) => f.deleteNewest(3), false));
const cur2 = new Set(readFeed(new Feed(1000), 100, (f) => f.deleteNewest(3), true));
assert.ok(off2.size < cur2.size);                         // offset perde itens depois de remoções

// snowflake
let t = 1_704_067_200_000n + 5000n;
const sf = new Snowflake(7, () => t);
const a = sf.next();
const b = sf.next();
assert.ok(b > a && ((a >> 12n) & 1023n) === 7n);
t += 1n;
assert.ok(sf.next() > b);
const many = new Set<bigint>();
let prev = -1n;
const sf2 = new Snowflake(1, () => { t += 1n; return t; });
for (let i = 0; i < 10000; i++) { const x = sf2.next(); assert.ok(x > prev); prev = x; many.add(x); }
assert.equal(many.size, 10000);
let c = 5000n;
const sf3 = new Snowflake(1, () => c);
sf3.next();
c -= 1n;
assert.throws(() => sf3.next());   // relógio voltou
assert.throws(() => new Snowflake(2000));
console.log("OK");
