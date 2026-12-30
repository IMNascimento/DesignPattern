// Mecanismos de proteção contra carga (TypeScript): limitadores, circuit breaker, chave de idempotência e balanceadores.
// O relógio entra por parâmetro (`now`, em segundos), como na versão em Python.

// ---- Rate limiting -----------------------------------------------------------------------------------------------------------
export class FixedWindow {
  limit: number;
  windowS: number;
  #start = 0;
  #count = 0;
  constructor(limit: number, windowS = 1) {
    this.limit = limit;
    this.windowS = windowS;
  }
  allow(now: number): boolean {
    const start = Math.floor(now / this.windowS) * this.windowS;
    if (start !== this.#start) {
      this.#start = start;
      this.#count = 0;
    }
    if (this.#count < this.limit) {
      this.#count++;
      return true;
    }
    return false;
  }
}

export class SlidingWindowLog {
  limit: number;
  windowS: number;
  #log: number[] = [];
  #head = 0;
  constructor(limit: number, windowS = 1) {
    this.limit = limit;
    this.windowS = windowS;
  }
  allow(now: number): boolean {
    while (this.#head < this.#log.length && this.#log[this.#head]! <= now - this.windowS) this.#head++;
    if (this.#log.length - this.#head < this.limit) {
      this.#log.push(now);
      return true;
    }
    return false;
  }
}

export class TokenBucket {
  rate: number;
  capacity: number;
  #tokens: number;
  #last: number | undefined;
  constructor(rate: number, capacity: number) {
    this.rate = rate;
    this.capacity = capacity;
    this.#tokens = capacity;
  }
  allow(now: number, cost = 1): boolean {
    if (this.#last !== undefined) this.#tokens = Math.min(this.capacity, this.#tokens + (now - this.#last) * this.rate);
    this.#last = now;
    if (this.#tokens >= cost) {
      this.#tokens -= cost;
      return true;
    }
    return false;
  }
}

// ---- Circuit breaker --------------------------------------------------------------------------------------------------------
export class CircuitOpen extends Error {}
export class CircuitBreaker {
  state: "closed" | "open" | "half_open" = "closed";
  failureThreshold: number;
  resetTimeoutS: number;
  #fails = 0;
  #openedAt = 0;
  #probing = false;
  constructor(failureThreshold = 5, resetTimeoutS = 5) {
    this.failureThreshold = failureThreshold;
    this.resetTimeoutS = resetTimeoutS;
  }
  async call<T>(fn: () => Promise<T>, now: number): Promise<T> {
    if (this.state === "open") {
      if (now - this.#openedAt < this.resetTimeoutS) throw new CircuitOpen();
      this.state = "half_open";
      this.#probing = false;
    }
    if (this.state === "half_open") {
      if (this.#probing) throw new CircuitOpen(); // só uma sonda por vez
      this.#probing = true;
    }
    try {
      const r = await fn();
      this.state = "closed";
      this.#fails = 0;
      this.#probing = false;
      return r;
    } catch (e) {
      this.#fails++;
      if (this.state === "half_open" || this.#fails >= this.failureThreshold) {
        this.state = "open";
        this.#openedAt = now;
        this.#probing = false;
      }
      throw e;
    }
  }
}

// ---- Chave de idempotência --------------------------------------------------------------------------------------------------
export interface Charge { id: string; valor: number; cliente: string }
interface Entry { fp: string; response?: Charge }
export class PaymentApi {
  charges: Charge[] = [];
  replays = 0;
  #store = new Map<string, Entry>();
  #next = 1;
  async charge(body: { cliente: string; valor: number }, key?: string): Promise<[number, Charge | { erro: string }]> {
    if (key === undefined) return [200, await this.#doCharge(body)];
    const fp = JSON.stringify([body.cliente, body.valor]);
    const rec = this.#store.get(key);
    if (rec !== undefined) {
      if (rec.fp !== fp) return [422, { erro: "a chave já foi usada com outro corpo" }];
      if (rec.response === undefined) return [409, { erro: "requisição com esta chave ainda em andamento" }];
      this.replays++;
      return [200, rec.response]; // a resposta ORIGINAL
    }
    const mine: Entry = { fp };
    this.#store.set(key, mine); // verificar e registrar sem ceder o controle: não há await entre o get e o set
    mine.response = await this.#doCharge(body);
    return [200, mine.response];
  }
  async #doCharge(body: { cliente: string; valor: number }): Promise<Charge> {
    await new Promise<void>((r) => setTimeout(r, 1));
    const c = { id: `ch_${this.#next++}`, valor: body.valor, cliente: body.cliente };
    this.charges.push(c);
    return c;
  }
}

// ---- Balanceadores ------------------------------------------------------------------------------------------------------------
export function fnv1a(s: string): number {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return h >>> 0;
}
export interface Balancer { pick(key: string): number; start(i: number): void; finish(i: number): void }
export class RoundRobin implements Balancer {
  #n: number;
  #seq = 0;
  constructor(n: number) {
    this.#n = n;
  }
  pick(_key: string): number {
    return this.#seq++ % this.#n;
  }
  start(_i: number): void {}
  finish(_i: number): void {}
}
export class HashByKey implements Balancer {
  #n: number;
  constructor(n: number) {
    this.#n = n;
  }
  pick(key: string): number {
    return fnv1a(key) % this.#n;
  }
  start(_i: number): void {}
  finish(_i: number): void {}
}
export class LeastConnections implements Balancer {
  #active: number[];
  constructor(n: number) {
    this.#active = new Array<number>(n).fill(0);
  }
  pick(_key: string): number {
    let best = 0;
    for (let i = 1; i < this.#active.length; i++) if (this.#active[i]! < this.#active[best]!) best = i;
    return best;
  }
  start(i: number): void {
    this.#active[i]!++;
  }
  finish(i: number): void {
    this.#active[i]!--;
  }
}
