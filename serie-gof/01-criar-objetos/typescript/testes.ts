import assert from "node:assert/strict";
import {
  CallableNotifier, EmailChannel, EmailNotifier, EmailStack, MessageBuilder, MutableMessageBuilder,
  SmsNotifier, SmsStack, sendWelcome,
} from "./notificacoes.ts";

// Factory Method
assert.ok(new EmailNotifier().notify("ana@x.com", "oi").startsWith("email para ana@x.com"));
assert.equal(new SmsNotifier().notify("+55", "x".repeat(500)), "sms para +55: " + "x".repeat(160));
assert.equal(new CallableNotifier(() => new EmailChannel()).notify("a", "b"), "email para a: b");

// Abstract Factory
assert.equal(sendWelcome(new SmsStack(), "+5511", "Ana", 0), "[sms-gateway] +5511: Olá, Ana!");
assert.ok(sendWelcome(new EmailStack(), "ana@x.com", "Ana", 0).startsWith("[smtp] ana@x.com: Assunto:"));
assert.equal(sendWelcome(new SmsStack(), "+5511", "Ana", 30), "limite excedido");
assert.notEqual(sendWelcome(new EmailStack(), "a@x", "Ana", 30), "limite excedido");

// Builder imutável: a base não muda
const base = MessageBuilder.create().to("a@x.com").subject("oi");
const m1 = base.body("um").build();
const m2 = base.body("dois").priority(1).build();
assert.deepEqual([m1.body, m1.priority, m2.body, m2.priority], ["um", 3, "dois", 1]);
assert.throws(() => MessageBuilder.create().subject("s").body("b").build());
assert.throws(() => base.body("b").priority(9).build());

// Builder mutável: compartilha estado
const b = new MutableMessageBuilder().to("a@x.com").subject("oi").body("1");
const k1 = b.build();
b.body("2");
assert.equal(k1.body, "1");
assert.equal(b.build().body, "2");
assert.throws(() => new MutableMessageBuilder().to("a").subject("s").build());

// Equivalência
const x = MessageBuilder.create().to("a").to("b").cc("c").subject("s").body("b").attach("f").tag("t").priority(2).build();
const y = new MutableMessageBuilder().to("a").to("b").cc("c").subject("s").body("b").attach("f").tag("t").priority(2).build();
assert.deepEqual(x, y);
console.log("ok: todos os testes de TypeScript passaram");
