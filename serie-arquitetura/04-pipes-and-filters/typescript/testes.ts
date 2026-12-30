import assert from "node:assert/strict";
import { aggregate, enrich, genLines, parse, runArrays, runGenerators, validate } from "./pipeline.ts";

const a = runGenerators(genLines(5000));
const b = runArrays(genLines(5000));
assert.deepEqual([...a], [...b]);
assert.equal(a.size, 50);

assert.throws(() => runGenerators(genLines(100, 10)), /bad line/);
const dead: string[] = [];
runGenerators(genLines(100, 10), dead);
assert.equal(dead.length, 10);

// preguiça: pedir 5 resultados lê só 5 linhas da fonte
let read = 0;
function* src() {
  for (const ln of genLines(1_000_000)) {
    read++;
    yield ln;
  }
}
const it = enrich(validate(parse(src())));
for (let i = 0; i < 5; i++) it.next();
assert.equal(read, 5);
void aggregate;
console.log("OK");
