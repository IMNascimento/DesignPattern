import assert from "node:assert/strict";
import {
  Alert, CheckoutFacade, EmailChannel, Inventory, Ledger, LegacyBankAdapter, LegacyBankSdk, Mailer, ModernPspAdapter,
  ModernPspSdk, Report, Shipping, SlackChannel, SmsChannel, type Channel,
} from "./pagamentos.ts";

// Adapter
for (const gw of [new LegacyBankAdapter(new LegacyBankSdk()), new ModernPspAdapter(new ModernPspSdk())]) {
  assert.equal(gw.charge(2500, "BRL", "ok-123").ok, true);
  assert.equal(gw.charge(2500, "BRL", "bad-123").ok, false);
  assert.equal(gw.charge(200_000, "BRL", "ok-123").ok, false);
}
assert.equal(new LegacyBankSdk().makePayment(2500, "ok-1").status, "DENIED"); // centavos tratados como reais
assert.throws(() => new ModernPspSdk().createCharge(100, "BRL", "ok-1"));
assert.equal(new ModernPspAdapter(new ModernPspSdk()).charge(100, "BRL", "ok-1").ok, true);

// Facade
const build = (token: string) => {
  const inv = new Inventory({ A: 3 });
  const led = new Ledger();
  const mail = new Mailer();
  const f = new CheckoutFacade(inv, new ModernPspAdapter(new ModernPspSdk()), new Shipping(), led, mail);
  return { inv, led, mail, run: () => f.placeOrder({ sku: "A", qty: 2, unitCents: 5000, email: "a@x.com", cardToken: token }) };
};
const happy = build("ok-1");
assert.deepEqual(happy.run(), { ok: true, tracking: "TRK-A-2" });
assert.equal(happy.inv.stock["A"], 1);
const sad = build("bad-1");
assert.equal(sad.run().reason, "pagamento recusado");
assert.equal(sad.inv.stock["A"], 3); // a reserva foi devolvida
assert.equal(sad.led.entries.length + sad.mail.sent.length, 0);

// Bridge: qualquer abstração com qualquer canal, e um canal novo custa uma classe
const channels: Channel[] = [new EmailChannel(), new SmsChannel(), new SlackChannel()];
for (const ch of channels) {
  assert.ok(new Alert(ch).send("ops", "x").includes("ALERTA: x"));
  assert.ok(new Report(ch).send("ops", "x").includes("Relatório diário: x"));
}
const teams: Channel = { deliver: (to, text) => `[teams] ${to}: ${text}` };
assert.equal(new Alert(teams).send("ops", "x"), "[teams] ops: ALERTA: x");
assert.equal(Math.trunc(19.99 * 100), 1998);
assert.equal(new LegacyBankAdapter(new LegacyBankSdk()).charge(1999, "BRL", "ok-1").id, "LB-1998");
console.log("ok: todos os testes de TypeScript passaram");
