// Artigo 1 da série de OO: objeto, estado e encapsulamento.
// Regra (invariante): saldo nunca abaixo de -limite; valores são inteiros positivos em centavos.

export class InvalidAmount extends Error {}
export class InsufficientFunds extends Error {}
export class ClosedAccount extends Error {}

// 1. O saco de campos: nada protege a regra.
export class BagAccount {
  owner: string;
  balance: number;
  limit: number;
  closed: boolean;
  history: number[];
  constructor(owner: string, balance = 0, limit = 0) {
    this.owner = owner;
    this.balance = balance;
    this.limit = limit;
    this.closed = false;
    this.history = [];
  }
}

// 2. `private` do TypeScript some na compilação: em runtime o campo é público.
export class TsPrivateAccount {
  private balance = 0;
  getBalance(): number {
    return this.balance;
  }
}

// 3. `#campo` é privado de verdade em runtime.
export class Account {
  readonly #owner: string;
  #balance = 0;
  readonly #limit: number;
  #closed = false;
  #history: number[] = [];

  constructor(owner: string, limit = 0) {
    if (!Number.isInteger(limit) || limit < 0) throw new InvalidAmount("limit must be an integer >= 0");
    this.#owner = owner;
    this.#limit = limit;
  }

  get owner(): string {
    return this.#owner;
  }
  get balance(): number {
    return this.#balance;
  }
  get history(): readonly number[] {
    return [...this.#history]; // cópia: quem lê não altera o interno
  }

  #check(amount: number): void {
    if (this.#closed) throw new ClosedAccount(this.#owner);
    if (!Number.isInteger(amount) || amount <= 0) throw new InvalidAmount(`amount must be a positive integer, got ${amount}`);
  }

  deposit(amount: number): void {
    this.#check(amount);
    this.#balance += amount;
    this.#history.push(amount);
  }

  withdraw(amount: number): void {
    this.#check(amount);
    if (this.#balance - amount < -this.#limit) {
      throw new InsufficientFunds(`balance ${this.#balance}, limit ${this.#limit}, asked ${amount}`);
    }
    this.#balance -= amount;
    this.#history.push(-amount);
  }

  close(): void {
    if (this.#balance < 0) throw new InsufficientFunds("cannot close an account in debt");
    this.#closed = true;
  }
}
