// Artigo 2 da série de OO: abstração e interface.

export class PaymentDeclined extends Error {}
export class DuplicateOrder extends Error {}
export class OrderNotFound extends Error {}

// Interface: só existe para o checker. Estrutural: qualquer objeto com `charge` serve.
export interface Gateway {
  charge(amountCents: number, token: string): string;
}

// Classe abstrata: existe em execução e permite `instanceof`. Nominal.
export abstract class GatewayBase {
  abstract charge(amountCents: number, token: string): string;
}

export class FakeGateway extends GatewayBase {
  charges: Array<[number, string]> = [];
  charge(amountCents: number, token: string): string {
    this.charges.push([amountCents, token]);
    return `rcpt-${this.charges.length}`;
  }
}

// Não herda nem declara `implements`: cabe na interface só pela forma.
export const structuralGateway = {
  charge(_amountCents: number, _token: string): string {
    return "rcpt-structural";
  },
};

export class DecliningGateway implements Gateway {
  charge(_amountCents: number, token: string): string {
    throw new PaymentDeclined(token);
  }
}

// Checagem em execução de uma interface: precisa de um type guard escrito à mão.
export function isGateway(x: unknown): x is Gateway {
  return typeof x === "object" && x !== null && typeof (x as { charge?: unknown }).charge === "function";
}

export class Checkout {
  #gateway: Gateway;
  constructor(gateway: Gateway) {
    this.#gateway = gateway;
  }
  pay(amountCents: number, token: string): string {
    if (amountCents <= 0) throw new RangeError("amount must be positive");
    return this.#gateway.charge(amountCents, token);
  }
}

// Repositório: o contrato inclui os erros.
export interface OrderRepo {
  add(id: string, total: number): void; // DuplicateOrder se existir
  get(id: string): number; // OrderNotFound se não existir
  getMany(ids: string[]): Map<string, number>;
}

export class MemoryRepo implements OrderRepo {
  #d = new Map<string, number>();
  add(id: string, total: number): void {
    if (this.#d.has(id)) throw new DuplicateOrder(id);
    this.#d.set(id, total);
  }
  get(id: string): number {
    const v = this.#d.get(id);
    if (v === undefined) throw new OrderNotFound(id);
    return v;
  }
  getMany(ids: string[]): Map<string, number> {
    const out = new Map<string, number>();
    for (const i of ids) {
      const v = this.#d.get(i);
      if (v !== undefined) out.set(i, v);
    }
    return out;
  }
}

// Um "driver" simulado que lança um erro com a sua própria forma (como um driver real).
export class DriverError extends Error {
  code: string;
  constructor(code: string) {
    super(code);
    this.code = code;
  }
}

export class LeakyDriverRepo implements OrderRepo {
  #rows = new Map<string, number>();
  add(id: string, total: number): void {
    if (this.#rows.has(id)) throw new DriverError("UNIQUE_VIOLATION"); // escapa
    this.#rows.set(id, total);
  }
  get(id: string): number {
    const v = this.#rows.get(id);
    if (v === undefined) throw new OrderNotFound(id);
    return v;
  }
  getMany(ids: string[]): Map<string, number> {
    return new Map(ids.filter((i) => this.#rows.has(i)).map((i) => [i, this.#rows.get(i)!]));
  }
}

export class DriverRepo extends LeakyDriverRepo {
  override add(id: string, total: number): void {
    try {
      super.add(id, total);
    } catch (e) {
      if (e instanceof DriverError && e.code === "UNIQUE_VIOLATION") throw new DuplicateOrder(id);
      throw e;
    }
  }
}

export function placeOrder(repo: OrderRepo, id: string, total: number): boolean {
  try {
    repo.add(id, total);
    return true;
  } catch (e) {
    if (e instanceof DuplicateOrder) return false;
    throw e;
  }
}
