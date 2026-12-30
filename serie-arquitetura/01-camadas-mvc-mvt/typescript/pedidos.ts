// Artigo 1 da série de arquitetura: as mesmas variantes em TypeScript, sem framework.
// O "banco" é em memória e conta as consultas, para mostrar o N+1 sem depender de um ORM.

export interface ItemRow { orderId: number; qty: number; unitCents: number }
export interface OrderRow { id: number; customerId: number; number: number }

export class Db {
  queries = 0;
  orders: OrderRow[];
  items: ItemRow[];
  customerNames: Map<number, string>;
  constructor(orders: OrderRow[], items: ItemRow[], customerNames: Map<number, string>) {
    this.orders = orders;
    this.items = items;
    this.customerNames = customerNames;
  }
  customerName(id: number): string { this.queries++; return this.customerNames.get(id)!; }
  ordersOf(customerId: number): OrderRow[] { this.queries++; return this.orders.filter((o) => o.customerId === customerId).sort((a, b) => a.number - b.number); }
  itemsOf(orderId: number): ItemRow[] { this.queries++; return this.items.filter((i) => i.orderId === orderId); }
  itemsOfMany(ids: number[]): ItemRow[] { this.queries++; const s = new Set(ids); return this.items.filter((i) => s.has(i.orderId)); }
}

const total = (items: ItemRow[]): number => items.reduce((t, i) => t + i.qty * i.unitCents, 0);
const render = (name: string, rows: Array<{ number: number; total: number }>): string =>
  `<h1>${name}</h1><ul>${rows.map((r) => `<li>#${r.number}: ${r.total}</li>`).join("")}</ul>`;

// A: handler gordo e ingênuo (N+1)
export function ordersA(db: Db, customerId: number): string {
  const name = db.customerName(customerId);
  return render(name, db.ordersOf(customerId).map((o) => ({ number: o.number, total: total(db.itemsOf(o.id)) })));
}

// B: camadas (handler -> serviço -> repositório), com consulta em lote
export class Repo {
  #db: Db;
  constructor(db: Db) { this.#db = db; }
  customerName(id: number): string { return this.#db.customerName(id); }
  ordersWithItems(customerId: number): Array<{ number: number; items: ItemRow[] }> {
    const orders = this.#db.ordersOf(customerId);
    const items = this.#db.itemsOfMany(orders.map((o) => o.id));
    return orders.map((o) => ({ number: o.number, items: items.filter((i) => i.orderId === o.id) }));
  }
}
export class OrderService {
  #repo: Repo;
  constructor(repo: Repo) { this.#repo = repo; }
  listForCustomer(id: number): { name: string; rows: Array<{ number: number; total: number }> } {
    return { name: this.#repo.customerName(id), rows: this.#repo.ordersWithItems(id).map((o) => ({ number: o.number, total: total(o.items) })) };
  }
}
export function ordersB(service: OrderService, customerId: number): string {
  const { name, rows } = service.listForCustomer(customerId);
  return render(name, rows);
}
