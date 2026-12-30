import assert from "node:assert/strict";
import { percentil, resumir } from "./estatisticas.ts";

const l = Array.from({ length: 100 }, (_, i) => i + 1); // 1..100
assert.equal(percentil(l, 0.5), 51);
assert.equal(percentil(l, 0.99), 100);
assert.throws(() => percentil([], 0.5), RangeError);
const r = resumir([5, 1, 3, 2, 4], 2, 10);
assert.deepEqual([r.requisicoes, r.erros, r.rps, r.p50_ms], [5, 2, 0.5, 3]);
console.log("OK");
