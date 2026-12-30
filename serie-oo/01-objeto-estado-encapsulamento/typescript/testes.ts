import assert from "node:assert/strict";
import { Account, BagAccount, ClosedAccount, InsufficientFunds, InvalidAmount, TsPrivateAccount } from "./contas.ts";

const b = new BagAccount("ana");
b.balance = -1e9;
b.closed = true;
assert.equal(b.balance, -1e9);

const a = new Account("ana", 100);
a.deposit(500);
a.withdraw(550);
assert.equal(a.balance, -50);
assert.throws(() => a.withdraw(100), InsufficientFunds);
assert.equal(a.balance, -50);
assert.throws(() => a.deposit(-5), InvalidAmount);
assert.throws(() => a.deposit(1.5), InvalidAmount);
assert.throws(() => a.close(), InsufficientFunds);
a.deposit(50);
a.close();
assert.throws(() => a.deposit(1), ClosedAccount);
assert.deepEqual([...a.history], [500, -550, 50]);

// a cópia protege o interno
(a.history as number[]).push(999);
assert.equal(a.history.length, 3);

// `#campo` não é alcançável de fora, nem por cast
assert.equal((a as any)["#balance"], undefined);
assert.deepEqual(Object.keys(a), []); // nenhum campo enumerável

// `private` do TS é só checagem de compilação
const t = new TsPrivateAccount();
(t as any).balance = -999;
assert.equal(t.getBalance(), -999);
assert.deepEqual(Object.keys(t), ["balance"]);

console.log("OK");
