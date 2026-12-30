// Artigo 3 da série de arquitetura (TypeScript): as mesmas janelas de falha, com um "banco" e um broker em memória.

export class Crash extends Error {}

export interface Event { type: string; orderId: number; eventId?: string; version?: number; status?: string }

export class Broker {
  queue: Array<{ id: number; body: Event; attempts: number }> = [];
  inFlight = new Map<number, { id: number; body: Event; attempts: number }>();
  dlq: Array<{ id: number; body: Event; attempts: number }> = [];
  published = 0;
  maxAttempts: number;
  #next = 1;
  constructor(maxAttempts = 3) {
    this.maxAttempts = maxAttempts;
  }
  publish(body: Event): void {
    this.queue.push({ id: this.#next++, body, attempts: 0 });
    this.published++;
  }
  receive() {
    const m = this.queue.shift();
    if (!m) return undefined;
    m.attempts++;
    this.inFlight.set(m.id, m);
    return m;
  }
  ack(m: { id: number }): void { this.inFlight.delete(m.id); }
  nack(m: { id: number; attempts: number }): void {
    this.inFlight.delete(m.id);
    const full = m as { id: number; body: Event; attempts: number };
    if (m.attempts >= this.maxAttempts) this.dlq.push(full);
    else this.queue.push(full);
  }
  redeliverUnacked(): number {
    const n = this.inFlight.size;
    for (const m of this.inFlight.values()) this.queue.push(m);
    this.inFlight.clear();
    return n;
  }
}

// "Banco": a transação é atômica porque as duas gravações acontecem em uma função só, ou não acontecem.
export class Db {
  orders = new Set<number>();
  outbox: Array<{ seq: number; orderId: number; sent: boolean }> = [];
  emails = new Map<number, number>();
  processed = new Set<string>();
  #seq = 1;
  insertOrder(id: number): void {
    if (this.orders.has(id)) throw new Error("duplicate order");
    this.orders.add(id);
  }
  placeWithOutbox(id: number): void {
    this.insertOrder(id); // se lançar, nada do outbox foi gravado
    this.outbox.push({ seq: this.#seq++, orderId: id, sent: false });
  }
}

export function placeDualWrite(db: Db, br: Broker, id: number, crashBetween = false): void {
  db.insertOrder(id);
  if (crashBetween) throw new Crash("after commit, before publish");
  br.publish({ type: "OrderPlaced", orderId: id });
}

export function relay(db: Db, br: Broker, crashAfterPublish = false): number {
  const rows = db.outbox.filter((r) => !r.sent);
  for (const r of rows) {
    br.publish({ type: "OrderPlaced", orderId: r.orderId, eventId: `outbox-${r.seq}` });
    if (crashAfterPublish) throw new Crash("after publish, before marking sent");
    r.sent = true;
  }
  return rows.length;
}

export function handleEmail(db: Db, ev: Event, dedup: boolean): void {
  if (dedup) {
    if (db.processed.has(ev.eventId!)) return;
    db.processed.add(ev.eventId!);
  }
  db.emails.set(ev.orderId, (db.emails.get(ev.orderId) ?? 0) + 1);
}

export function consume(db: Db, br: Broker, handler: (db: Db, ev: Event) => void): boolean {
  const m = br.receive();
  if (!m) return false;
  try {
    handler(db, m.body);
  } catch {
    br.nack(m);
    return true;
  }
  br.ack(m);
  return true;
}

export class StatusProjection {
  status = new Map<number, string>();
  version = new Map<number, number>();
  #useVersion: boolean;
  constructor(useVersion: boolean) { this.#useVersion = useVersion; }
  apply(ev: Event): void {
    if (this.#useVersion && ev.version! <= (this.version.get(ev.orderId) ?? 0)) return;
    this.status.set(ev.orderId, ev.status!);
    this.version.set(ev.orderId, ev.version!);
  }
}
