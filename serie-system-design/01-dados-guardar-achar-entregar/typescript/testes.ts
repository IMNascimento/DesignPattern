import assert from "node:assert/strict";
import { randomBytes } from "node:crypto";
import { ChunkStore, LruCache, SingleFlight, imbalance, shardLoads, signUrl, uploadResumable, verifyUrl } from "./padroes.ts";

// LRU
const c = new LruCache<string>(2);
const load = async (k: string) => k.toUpperCase();
await c.get("a", load); await c.get("b", load); await c.get("a", load); await c.get("c", load);
assert.deepEqual([c.hits, c.misses], [1, 3]);

// single-flight: 40 requisições simultâneas, 1 carga
let loads = 0;
const slow = async () => { loads++; await new Promise((r) => setTimeout(r, 20)); return "v"; };
const sf = new SingleFlight<string>();
await Promise.all(Array.from({ length: 40 }, () => sf.get("k", slow)));
assert.equal(loads, 1);
loads = 0;
await Promise.all(Array.from({ length: 40 }, () => slow()));
assert.equal(loads, 40);

// sharding: chave quente desequilibra, o sal espalha
const keys: string[] = [];
for (let i = 0; i < 20000; i++) keys.push(i % 3 === 0 ? "user1" : `user${i % 1000}`);
const heavy = imbalance(shardLoads(keys, 8));
const salted = imbalance(shardLoads(keys, 8, 8, new Set(["user1"])));
assert.ok(heavy > 2 && salted < 1.3, `${heavy} ${salted}`);

// URL assinada
const u = signUrl("/files/a.mp4", 1000, "s");
assert.ok(verifyUrl(u, "s", 999) && !verifyUrl(u, "s", 1001) && !verifyUrl(u.replace("a.mp4", "b.mp4"), "s", 999) && !verifyUrl("lixo", "s", 0));

// retomada
const data = randomBytes(1 << 20);
const st = new ChunkStore();
const sent = uploadResumable(data, 1 << 16, Math.floor(data.length * 0.9), st);
assert.ok(st.assemble(16).equals(data));
assert.ok(sent < data.length * 1.1);
console.log("OK");
