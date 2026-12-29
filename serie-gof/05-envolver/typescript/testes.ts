import assert from "node:assert/strict";
import {
  BigIndex, CachingRepo, FlakyRepo, LoggingRepo, RetryRepo, SlowRepo, cached, lazy, protect,
} from "./usuarios.ts";

// Decorator: mesma interface, mesmo resultado
assert.deepEqual(new SlowRepo().get(7), new LoggingRepo(new CachingRepo(new RetryRepo(new SlowRepo())), []).get(7));

// Cache evita a segunda chamada
const real = new SlowRepo();
const c = new CachingRepo(real);
c.get(1); c.get(1); c.get(2);
assert.equal(real.calls, 2);

// Retry se recupera de falha transitória e desiste no limite
const flaky = new FlakyRepo(2);
assert.equal(new RetryRepo(flaky, 3).get(5).id, 5);
assert.equal(flaky.calls, 3);
const flaky2 = new FlakyRepo(5);
assert.throws(() => new RetryRepo(flaky2, 3).get(5));
assert.equal(flaky2.calls, 3);

// A ordem importa: log por fora do cache vê tudo, por dentro vê só as faltas
const log1: string[] = [];
const log2: string[] = [];
const outer = new LoggingRepo(new CachingRepo(new SlowRepo()), log1);
const inner = new CachingRepo(new LoggingRepo(new SlowRepo(), log2));
for (const r of [outer, inner]) { r.get(1); r.get(1); r.get(1); }
assert.deepEqual([log1.length, log2.length], [3, 1]);

// Decorator de função
let calls = 0;
const slow = (x: number) => { calls += 1; return x * 2; };
const fast = cached(slow);
fast(2); fast(2); fast(3);
assert.equal(calls, 2);

// Proxy virtual: cria uma vez, no primeiro uso, e o instanceof funciona
BigIndex.built = 0;
const p = lazy(() => new BigIndex(1000));
assert.equal(BigIndex.built, 0);
assert.equal(p.lookup(10), 20);
assert.equal(p.lookup(11), 22);
assert.equal(BigIndex.built, 1);
assert.ok(p instanceof BigIndex);

// Proxy de proteção
const r2 = new SlowRepo();
assert.equal(protect(r2, "admin").get(1).id, 1);
assert.throws(() => protect(r2, "guest").get(1));
assert.equal(r2.calls, 1);
console.log("ok: todos os testes de TypeScript passaram");
