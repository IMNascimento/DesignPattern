import assert from "node:assert/strict";
import {
  Checkout, DecliningGateway, DriverError, DriverRepo, FakeGateway, GatewayBase, LeakyDriverRepo,
  MemoryRepo, OrderNotFound, PaymentDeclined, isGateway, placeOrder, structuralGateway,
} from "./pagamentos.ts";

assert.ok(new Checkout(new FakeGateway()).pay(100, "t").startsWith("rcpt"));
assert.equal(new Checkout(structuralGateway).pay(100, "t"), "rcpt-structural");
assert.throws(() => new Checkout(new DecliningGateway()).pay(1, "t"), PaymentDeclined);
assert.throws(() => new Checkout(new FakeGateway()).pay(0, "t"), RangeError);

// nominal: instanceof funciona; estrutural: não
assert.ok(new FakeGateway() instanceof GatewayBase);
assert.ok(!(structuralGateway instanceof GatewayBase));
// a interface não existe em execução: só um type guard escrito à mão checa
assert.ok(isGateway(structuralGateway));
assert.ok(!isGateway({}));

// vazamento de erro do driver
for (const repo of [new MemoryRepo(), new DriverRepo()]) {
  assert.equal(placeOrder(repo, "o1", 10), true);
  assert.equal(placeOrder(repo, "o1", 10), false);
}
const leaky = new LeakyDriverRepo();
assert.equal(placeOrder(leaky, "o1", 10), true);
assert.throws(() => placeOrder(leaky, "o1", 10), DriverError);

assert.throws(() => new MemoryRepo().get("x"), OrderNotFound);
const m = new MemoryRepo();
m.add("a", 1);
assert.deepEqual([...m.getMany(["a", "z"])], [["a", 1]]);
console.log("OK");
