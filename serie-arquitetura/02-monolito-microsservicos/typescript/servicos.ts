// Artigo 2 da série de arquitetura (TypeScript): as mesmas falhas parciais, com serviços simulados
// (assíncronos, sem rede) e falha injetada. Cada serviço tem o seu estado; não há transação entre eles.

export class Refused extends Error {}
export class Unavailable extends Error {}
export type Fault = null | "refuse" | "crash_before" | "crash_after";

export class Payment {
  charges = new Map<number, number>();
  refunds = new Set<number>();
  fault: Fault = null;
  #keys = new Set<string>();
  async charge(orderId: number, cents: number, key?: string): Promise<string> {
    if (key && this.#keys.has(key)) return "already-charged";
    this.charges.set(orderId, (this.charges.get(orderId) ?? 0) + cents);
    if (key) this.#keys.add(key);
    return "charged";
  }
  async refund(orderId: number): Promise<string> {
    this.refunds.add(orderId);
    return "refunded";
  }
  net(orderId: number): number {
    return this.refunds.has(orderId) ? 0 : (this.charges.get(orderId) ?? 0);
  }
}

export class Inventory {
  stock: Map<string, number>;
  reservations = new Map<number, [string, number]>();
  reserveEffects = 0;
  fault: Fault = null;
  faultMethods: Set<string> | null = null;
  #keys = new Set<string>();
  constructor(stock: Record<string, number>) {
    this.stock = new Map(Object.entries(stock));
  }
  #applies(method: string): Fault {
    return this.faultMethods === null || this.faultMethods.has(method) ? this.fault : null;
  }
  async reserve(orderId: number, sku: string, qty: number, key?: string): Promise<string> {
    const fault = this.#applies("reserve");
    if (fault === "refuse") throw new Refused("refused");
    if (fault === "crash_before") throw new Unavailable("crashed before acting");
    let result: string;
    if (key && this.#keys.has(key)) result = "already-reserved";
    else {
      if ((this.stock.get(sku) ?? 0) < qty) throw new Refused(`out of stock: ${sku}`);
      this.stock.set(sku, (this.stock.get(sku) ?? 0) - qty);
      this.reserveEffects += 1;
      this.reservations.set(orderId, [sku, qty]);
      if (key) this.#keys.add(key);
      result = "reserved";
    }
    if (fault === "crash_after") throw new Unavailable("crashed after acting: response lost");
    return result;
  }
  async status(orderId: number): Promise<string> {
    if (this.#applies("status") !== null) throw new Unavailable("status unavailable");
    return this.reservations.has(orderId) ? "reserved" : "none";
  }
}

export async function checkoutNaive(pay: Payment, inv: Inventory, orderId: number, sku: string, qty: number, cents: number): Promise<string> {
  await pay.charge(orderId, cents);
  await inv.reserve(orderId, sku, qty);
  return "ok";
}

export async function checkoutSaga(pay: Payment, inv: Inventory, orderId: number, sku: string, qty: number, cents: number, pending: Array<[string, number]>): Promise<string> {
  await pay.charge(orderId, cents, `charge-${orderId}`);
  let outcome: string;
  try {
    await inv.reserve(orderId, sku, qty, `reserve-${orderId}`);
    return "ok";
  } catch (e) {
    if (e instanceof Refused) outcome = "refused";
    else if (e instanceof Unavailable) {
      try {
        if ((await inv.status(orderId)) === "reserved") return "ok";
        outcome = "not-reserved";
      } catch {
        pending.push(["unknown", orderId]);
        return "pending";
      }
    } else throw e;
  }
  await pay.refund(orderId);
  return outcome;
}

export async function reserveWithRetry(inv: Inventory, orderId: number, sku: string, qty: number, key?: string, tries = 3): Promise<string> {
  let last: unknown;
  for (let i = 0; i < tries; i++) {
    try {
      return await inv.reserve(orderId, sku, qty, key);
    } catch (e) {
      if (!(e instanceof Unavailable)) throw e;
      last = e;
    }
  }
  throw last;
}
