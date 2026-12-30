// Artigo 3 da série de OO: associação, agregação e composição.

export class Customer {
  readonly name: string;
  constructor(name: string) {
    this.name = name;
  }
}

// Agregação: agrupa clientes que existem por conta própria.
export class Segment {
  readonly name: string;
  #customers: Customer[];
  constructor(name: string, customers: readonly Customer[]) {
    this.name = name;
    this.#customers = [...customers]; // cópia defensiva
  }
  add(c: Customer): void {
    if (!this.#customers.includes(c)) this.#customers.push(c);
  }
  get customers(): readonly Customer[] {
    return [...this.#customers];
  }
}

// O erro comum: guarda a lista do chamador.
export class AliasedSegment {
  readonly name: string;
  #customers: Customer[];
  constructor(name: string, customers: Customer[]) {
    this.name = name;
    this.#customers = customers;
  }
  get customers(): readonly Customer[] {
    return [...this.#customers];
  }
}

// Composição: só o Order cria LineItem.
export class LineItem {
  readonly sku: string;
  readonly qty: number;
  readonly unitCents: number;
  constructor(sku: string, qty: number, unitCents: number) {
    if (qty <= 0 || unitCents < 0) throw new RangeError("qty must be > 0 and price >= 0");
    this.sku = sku;
    this.qty = qty;
    this.unitCents = unitCents;
  }
  get total(): number {
    return this.qty * this.unitCents;
  }
}

// Associação com Customer (referência) e composição com LineItem (posse).
export class Order {
  readonly customer: Customer;
  #items: LineItem[] = [];
  constructor(customer: Customer) {
    this.customer = customer;
  }
  addItem(sku: string, qty: number, unitCents: number): LineItem {
    const item = new LineItem(sku, qty, unitCents);
    this.#items.push(item);
    return item;
  }
  get items(): readonly LineItem[] {
    return [...this.#items];
  }
  get total(): number {
    return this.#items.reduce((s, i) => s + i.total, 0);
  }
}

// Referência de volta (filho -> pai). Num coletor por rastreamento, o ciclo forte não vaza.
export class CyclicItem {
  readonly order: CyclicOrder;
  constructor(order: CyclicOrder) {
    this.order = order;
  }
}
export class CyclicOrder {
  items: CyclicItem[] = [];
  add(): CyclicItem {
    const it = new CyclicItem(this);
    this.items.push(it);
    return it;
  }
}
