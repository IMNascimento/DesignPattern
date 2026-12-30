import assert from "node:assert/strict";
import { Box, EmailNotifier, SilentNotifier, SmsNotifier, StrictSms, broadcast, checkContract, first, kind } from "./notificacoes.ts";

assert.deepEqual(broadcast([new EmailNotifier(), new SmsNotifier()], "ana", "oi"), ["email-1", "sms-1"]);
assert.deepEqual(checkContract(() => new EmailNotifier()), []);
assert.deepEqual(checkContract(() => new SmsNotifier()), []);
assert.equal(checkContract(() => new StrictSms()).length, 2);
assert.equal(checkContract(() => new SilentNotifier()).length, 4);
assert.throws(() => broadcast([new EmailNotifier(), new StrictSms()], "ana", "x".repeat(300)), RangeError);

assert.equal(new Box(3).map((v) => v + 1).get(), 4);
assert.equal(first(["a", "b"]), "a");
assert.equal(kind(1), "number");
assert.equal(kind("a"), "string");
assert.equal(kind([1]), "array");
assert.equal(kind({}), "other");
console.log("OK");
