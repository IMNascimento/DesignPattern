// Artigo 5 da série de arquitetura (TypeScript): agregado, repositório com bloqueio otimista e contextos.

export class DomainError extends Error {}
export class ConcurrentModification extends Error {}

export interface Item { sku: string; qty: number; unitCents: number }
export interface OrderPlaced { orderId: number; totalCents: number }

export class Order {
  static readonly MAX_TOTAL = 1_000_000;
  readonly id: number;
  status: string;
  version: number;
  #items: Item[];
  events: OrderPlaced[] = [];
  constructor(id: number, status = "open", version = 0, items: Item[] = []) {
    this.id = id;
    this.status = status;
    this.version = version;
    this.#items = items;
  }
  get items(): readonly Readonly<Item>[] {
    return this.#items.map((i) => ({ ...i })); // cópia: o chamador não fura o teto
  }
  get total(): number {
    return this.#items.reduce((t, i) => t + i.qty * i.unitCents, 0);
  }
  addItem(sku: string, qty: number, unitCents: number): void {
    if (this.status !== "open") throw new DomainError("order is not open");
    if (qty <= 0 || unitCents < 0) throw new DomainError("invalid quantity or price");
    if (this.total + qty * unitCents > Order.MAX_TOTAL) throw new DomainError("order total limit exceeded");
    const existing = this.#items.find((i) => i.sku === sku);
    if (existing) existing.qty += qty;
    else this.#items.push({ sku, qty, unitCents });
  }
  place(): void {
    if (this.#items.length === 0) throw new DomainError("empty order");
    this.status = "placed";
    this.events.push({ orderId: this.id, totalCents: this.total });
  }
  snapshot(): { status: string; items: Item[] } {
    return { status: this.status, items: this.#items.map((i) => ({ ...i })) };
  }
}

// "Banco" em memória com versão por pedido
export class OrderRepository {
  #rows = new Map<number, { status: string; version: number; items: Item[] }>();
  #optimistic: boolean;
  constructor(optimistic = true) {
    this.#optimistic = optimistic;
  }
  create(id: number): Order {
    this.#rows.set(id, { status: "open", version: 0, items: [] });
    return new Order(id);
  }
  load(id: number): Order {
    const r = this.#rows.get(id);
    if (!r) throw new Error(`no order ${id}`);
    return new Order(id, r.status, r.version, r.items.map((i) => ({ ...i })));
  }
  save(o: Order): void {
    const r = this.#rows.get(o.id)!;
    if (this.#optimistic && r.version !== o.version) throw new ConcurrentModification(`order ${o.id} changed since it was loaded`);
    const snap = o.snapshot();
    r.status = snap.status;
    r.items = snap.items;
    r.version += 1;
    o.version = r.version;
  }
}

export interface SalesCustomer { id: number; displayName: string; segment: string }
export interface BillingAccount { payerId: number; taxId: string; dueDay: number }
export const toBillingAccount = (c: SalesCustomer, taxId: string): BillingAccount => ({ payerId: c.id, taxId, dueDay: c.segment === "enterprise" ? 5 : 10 });
