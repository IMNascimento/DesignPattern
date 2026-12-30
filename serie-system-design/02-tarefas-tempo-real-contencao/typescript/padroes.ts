// Artigo 2 de system design (TypeScript): fila de jobs, contenção, workflow durável e pub/sub.

// ---- Fila de jobs com visibility timeout, recuo exponencial e fila de mortos ------------------------------------------------
interface Job { payload: unknown; status: "pending" | "running" | "done" | "dead"; attempts: number; availableAt: number; lockedUntil: number; result?: unknown }
export class JobStore {
  #jobs = new Map<number, Job>();
  #keys = new Map<string, number>();
  #next = 1;
  maxAttempts: number;
  visibilityS: number;
  backoffBaseS: number;
  constructor(maxAttempts = 3, visibilityS = 30, backoffBaseS = 1) {
    this.maxAttempts = maxAttempts;
    this.visibilityS = visibilityS;
    this.backoffBaseS = backoffBaseS;
  }
  submit(payload: unknown, key?: string): number {
    if (key !== undefined && this.#keys.has(key)) return this.#keys.get(key)!;
    const id = this.#next++;
    this.#jobs.set(id, { payload, status: "pending", attempts: 0, availableAt: 0, lockedUntil: 0 });
    if (key !== undefined) this.#keys.set(key, id);
    return id;
  }
  claim(now: number): [number, Job] | undefined {
    for (const [id, j] of this.#jobs) {
      const ready = j.status === "pending" && j.availableAt <= now;
      const expired = j.status === "running" && j.lockedUntil <= now;
      if (ready || expired) {
        j.status = "running";
        j.attempts++;
        j.lockedUntil = now + this.visibilityS;
        return [id, { ...j }];
      }
    }
    return undefined;
  }
  heartbeat(id: number, now: number): void {
    this.#jobs.get(id)!.lockedUntil = now + this.visibilityS;
  }
  complete(id: number, result: unknown): void {
    const j = this.#jobs.get(id)!;
    if (j.status === "running") {
      j.status = "done";
      j.result = result;
    }
  }
  fail(id: number, now: number): string {
    const j = this.#jobs.get(id)!;
    if (j.attempts >= this.maxAttempts) j.status = "dead";
    else {
      j.status = "pending";
      j.availableAt = now + this.backoffBaseS * 2 ** (j.attempts - 1);
    }
    return j.status;
  }
  status(id: number): { status: string; attempts: number; result?: unknown } {
    const j = this.#jobs.get(id)!;
    return { status: j.status, attempts: j.attempts, result: j.result };
  }
}

// ---- Contenção: leitura, "ida e volta" assíncrona, escrita ----------------------------------------------------------------------
export class TicketDb {
  stock: number;
  version = 0;
  constructor(stock: number) {
    this.stock = stock;
  }
}
const roundTrip = () => new Promise<void>((r) => setTimeout(r, 1));

export async function buyNaive(db: TicketDb): Promise<boolean> {
  const stock = db.stock;
  if (stock <= 0) return false;
  await roundTrip(); // entre a leitura e a escrita, outra requisição pode entrar
  db.stock = stock - 1;
  return true;
}
export async function buyOptimistic(db: TicketDb, retries: { n: number }): Promise<boolean> {
  for (;;) {
    const { stock, version } = db;
    if (stock <= 0) return false;
    await roundTrip();
    if (db.version === version) {
      db.stock -= 1;
      db.version += 1;
      return true;
    }
    retries.n++;
  }
}
export function buyAtomic(db: TicketDb): boolean {
  if (db.stock > 0) {
    db.stock -= 1; // a verificação e a escrita acontecem sem ceder o controle
    return true;
  }
  return false;
}

// ---- Workflow durável ------------------------------------------------------------------------------------------------------------------------
export class Crash extends Error {}
export class DurableWorkflow {
  #store = new Map<string, { next: number; state: Record<string, unknown>; done: boolean }>();
  #steps: Array<[string, (s: Record<string, unknown>) => Record<string, unknown>]>;
  constructor(steps: Array<[string, (s: Record<string, unknown>) => Record<string, unknown>]>) {
    this.#steps = steps;
  }
  start(id: string, state: Record<string, unknown>): void {
    if (!this.#store.has(id)) this.#store.set(id, { next: 0, state, done: false });
  }
  run(id: string, crashAfter?: number): Record<string, unknown> {
    const w = this.#store.get(id)!;
    if (w.done) return w.state;
    for (let i = w.next; i < this.#steps.length; i++) {
      w.state = this.#steps[i]![1](w.state);
      w.next = i + 1; // o passo só conta depois de gravado
      if (crashAfter === i) throw new Crash(`crashed after ${this.#steps[i]![0]}`);
    }
    w.done = true;
    return w.state;
  }
}

// ---- Pub/sub entre servidores ---------------------------------------------------------------------------------------------------------------
export class Broker {
  #subs: Array<(m: string) => void> = [];
  subscribe(fn: (m: string) => void): void {
    this.#subs.push(fn);
  }
  publish(m: string): void {
    for (const f of this.#subs) f(m);
  }
}
export class ChatServer {
  clients = new Map<string, string[]>();
  #broker?: Broker;
  constructor(broker?: Broker) {
    this.#broker = broker;
    broker?.subscribe((m) => this.#deliver(m));
  }
  connect(user: string): string[] {
    const inbox: string[] = [];
    this.clients.set(user, inbox);
    return inbox;
  }
  #deliver(m: string): void {
    for (const inbox of this.clients.values()) inbox.push(m);
  }
  send(m: string): void {
    if (this.#broker) this.#broker.publish(m);
    else this.#deliver(m);
  }
}
