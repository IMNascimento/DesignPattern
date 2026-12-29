// Strategy, State e Template Method no mesmo domínio: pedidos de uma loja.

// ------------------------------------------------------------------- Strategy
export interface ShippingStrategy {
  cost(weightKg: number, distanceKm: number): number;
}

export class StandardShipping implements ShippingStrategy {
  cost(weightKg: number, distanceKm: number): number {
    return 5 + 0.8 * weightKg + 0.02 * distanceKm;
  }
}

export class ExpressShipping implements ShippingStrategy {
  cost(weightKg: number, distanceKm: number): number {
    return 12 + 1.5 * weightKg + 0.05 * distanceKm;
  }
}

export class PickupShipping implements ShippingStrategy {
  cost(): number {
    return 0;
  }
}

export class Checkout {
  shipping: ShippingStrategy;
  constructor(shipping: ShippingStrategy) {
    this.shipping = shipping;
  }
  total(itemsTotal: number, weightKg: number, distanceKm: number): number {
    return itemsTotal + this.shipping.cost(weightKg, distanceKm);
  }
}

// Em TypeScript, uma função também é uma estratégia.
export type ShippingFn = (weightKg: number, distanceKm: number) => number;
export const shippingFuncs: Record<string, ShippingFn> = {
  standard: (w, d) => 5 + 0.8 * w + 0.02 * d,
  express: (w, d) => 12 + 1.5 * w + 0.05 * d,
  pickup: () => 0,
};

// ---------------------------------------------------------------------- State
export class IllegalTransition extends Error {}

abstract class OrderState {
  abstract readonly name: string;
  pay(_order: Order): void { throw new IllegalTransition(`não dá para pagar um pedido ${this.name}`); }
  ship(_order: Order): void { throw new IllegalTransition(`não dá para enviar um pedido ${this.name}`); }
  deliver(_order: Order): void { throw new IllegalTransition(`não dá para entregar um pedido ${this.name}`); }
  cancel(_order: Order): void { throw new IllegalTransition(`não dá para cancelar um pedido ${this.name}`); }
}

class Pending extends OrderState {
  readonly name = "pendente";
  override pay(order: Order): void { order.setState(new Paid()); }
  override cancel(order: Order): void { order.setState(new Canceled()); }
}
class Paid extends OrderState {
  readonly name = "pago";
  override ship(order: Order): void { order.setState(new Shipped()); }
  override cancel(order: Order): void { order.setState(new Canceled()); }
}
class Shipped extends OrderState {
  readonly name = "enviado";
  override deliver(order: Order): void { order.setState(new Delivered()); }
}
class Delivered extends OrderState {
  readonly name = "entregue";
}
class Canceled extends OrderState {
  readonly name = "cancelado";
}

export class Order {
  private state: OrderState = new Pending();
  setState(next: OrderState): void { this.state = next; }
  get status(): string { return this.state.name; }
  pay(): void { this.state.pay(this); }
  ship(): void { this.state.ship(this); }
  deliver(): void { this.state.deliver(this); }
  cancel(): void { this.state.cancel(this); }
}

// Alternativa: tabela de transições, tipada pelos próprios estados e eventos.
export type Status = "pendente" | "pago" | "enviado" | "entregue" | "cancelado";
export type OrderEvent = "pay" | "ship" | "deliver" | "cancel";

const transitions: Partial<Record<Status, Partial<Record<OrderEvent, Status>>>> = {
  pendente: { pay: "pago", cancel: "cancelado" },
  pago: { ship: "enviado", cancel: "cancelado" },
  enviado: { deliver: "entregue" },
};

export class TableOrder {
  status: Status = "pendente";
  apply(event: OrderEvent): void {
    const next = transitions[this.status]?.[event];
    if (next === undefined) throw new IllegalTransition(`não dá para ${event} um pedido ${this.status}`);
    this.status = next;
  }
}

// ------------------------------------------------------------- Template Method
export interface ImportResult {
  read: number;
  valid: number;
  saved: number;
}
export type Row = Record<string, string | number | undefined>;

export abstract class OrderImporter {
  // O esqueleto é fixo: ler, validar, transformar, gravar. As etapas variam.
  run(raw: string): ImportResult {
    const rows = this.parse(raw);
    const valid = rows.filter((r) => this.validate(r));
    const items = valid.map((r) => this.transform(r));
    this.save(items);
    return { read: rows.length, valid: valid.length, saved: items.length };
  }

  protected abstract parse(raw: string): Row[];
  protected validate(row: Row): boolean {
    return Boolean(row.id) && Number(row.total ?? 0) >= 0;
  }
  protected transform(row: Row): Row {
    return { id: String(row.id), total: Number(row.total) };
  }
  protected abstract save(items: Row[]): void;
}

export class JsonImporter extends OrderImporter {
  readonly store: Row[] = [];
  protected parse(raw: string): Row[] {
    return JSON.parse(raw) as Row[];
  }
  protected override validate(row: Row): boolean {
    return super.validate(row) && (row.currency ?? "BRL") === "BRL";
  }
  protected save(items: Row[]): void {
    this.store.push(...items);
  }
}

export class CsvImporter extends OrderImporter {
  readonly store: Row[] = [];
  protected parse(raw: string): Row[] {
    const [head, ...lines] = raw.split("\n");
    const cols = head!.split(",");
    return lines.map((l) => Object.fromEntries(l.split(",").map((v, i) => [cols[i]!, v])) as Row);
  }
  protected save(items: Row[]): void {
    this.store.push(...items);
  }
}
