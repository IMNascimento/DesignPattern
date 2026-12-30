import assert from "node:assert/strict";
import { applyCoupon as n0 } from "./nivel0.ts";
import { applyCoupon as n1 } from "./nivel1.ts";
import { applyCoupon as n2 } from "./nivel2.ts";

const casos: Array<[number, string, number]> = [
  [10000, "BEMVINDO10", 9000], [10000, "MENOS5", 9500], [300, "MENOS5", 0], [10000, "INEXISTENTE", 10000],
  [10000, "BLACK20", 8000], [100000, "BLACK20", 95000],
];
for (const f of [n0, n1, n2]) for (const [total, code, expected] of casos) assert.equal(f(total, code), expected);
console.log("OK");
