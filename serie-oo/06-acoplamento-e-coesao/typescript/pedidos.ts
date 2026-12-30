// Artigo 6 da série de OO: acoplamento e coesão (versão em TypeScript).

export interface Address { street: string; city: string; state: string }
export interface AddressV2 { street: string; locality: string; state: string }

function isV1(a: Address | AddressV2): a is Address {
  return "city" in a;
}

export class Customer {
  readonly name: string;
  readonly address: Address | AddressV2;
  constructor(name: string, address: Address | AddressV2) {
    this.name = name;
    this.address = address;
  }
  city(): string {
    return isV1(this.address) ? this.address.city : this.address.locality; // único lugar que sabe a versão
  }
  state(): string {
    return this.address.state;
  }
}

// A: consumidores navegam a estrutura
export class OrderA {
  readonly customer: Customer;
  readonly totalCents: number;
  constructor(customer: Customer, totalCents: number) {
    this.customer = customer;
    this.totalCents = totalCents;
  }
}
export const shippingLabelA = (o: OrderA): string => `${o.customer.name}, ${(o.customer.address as Address).city}/${o.customer.address.state}`;
export const reportRowA = (o: OrderA): string => `${(o.customer.address as Address).city};${o.totalCents}`;

// B: Tell, Don't Ask
export class OrderB {
  #customer: Customer;
  #total: number;
  constructor(customer: Customer, total: number) {
    this.#customer = customer;
    this.#total = total;
  }
  shippingLabel(): string {
    return `${this.#customer.name}, ${this.#customer.city()}/${this.#customer.state()}`;
  }
  reportRow(): string {
    return `${this.#customer.city()};${this.#total}`;
  }
}

// Dependências injetadas
export interface Mailer { send(to: string, text: string): void }
export interface OrderRepo { save(id: number, total: number): void; load(id: number): number }

export class Pricing {
  #rate: number;
  constructor(rate: number) {
    this.#rate = rate;
  }
  total(qty: number, unit: number): number {
    const net = qty * unit;
    return net + Math.floor((net * this.#rate) / 100);
  }
}

export class OrderService {
  #pricing: Pricing;
  #repo: OrderRepo;
  #mailer: Mailer;
  constructor(pricing: Pricing, repo: OrderRepo, mailer: Mailer) {
    this.#pricing = pricing;
    this.#repo = repo;
    this.#mailer = mailer;
  }
  place(id: number, email: string, qty: number, unit: number): number {
    const total = this.#pricing.total(qty, unit);
    this.#repo.save(id, total);
    this.#mailer.send(email, `Pedido ${id}: ${total}`);
    return total;
  }
}

export class MemoryRepo implements OrderRepo {
  rows = new Map<number, number>();
  save(id: number, total: number): void { this.rows.set(id, total); }
  load(id: number): number { return this.rows.get(id)!; }
}
export class FakeMailer implements Mailer {
  sent: Array<[string, string]> = [];
  send(to: string, text: string): void { this.sent.push([to, text]); }
}
