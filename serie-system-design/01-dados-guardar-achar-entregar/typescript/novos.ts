// Mecanismos novos: consistent hashing, Bloom filter, paginação por cursor e IDs snowflake.
import { createHash } from "node:crypto";

export function h64(s: string): bigint {
  return createHash("sha256").update(s).digest().readBigUInt64BE(0);
}

// ---- Consistent hashing com nós virtuais ---------------------------------------------------------------------------
export class HashRing {
  #points: bigint[] = [];
  #owner = new Map<bigint, string>();
  #vnodes: number;
  constructor(nodes: string[], vnodes: number) {
    this.#vnodes = vnodes;
    for (const n of nodes) this.add(n);
  }
  add(node: string): void {
    for (let i = 0; i < this.#vnodes; i++) {
      const p = h64(`${node}#${i}`);
      this.#points.push(p);
      this.#owner.set(p, node);
    }
    this.#points.sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
  }
  remove(node: string): void {
    for (let i = 0; i < this.#vnodes; i++) {
      const p = h64(`${node}#${i}`);
      this.#owner.delete(p);
    }
    this.#points = this.#points.filter((p) => this.#owner.has(p));
  }
  get(key: string): string {
    const h = h64(key);
    let lo = 0;
    let hi = this.#points.length;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (this.#points[mid]! < h) lo = mid + 1;
      else hi = mid;
    }
    return this.#owner.get(this.#points[lo === this.#points.length ? 0 : lo]!)!;
  }
}
export const modNode = (key: string, n: number): number => Number(h64(key) % BigInt(n));

export function fractionMoved(keys: string[], before: (k: string) => unknown, after: (k: string) => unknown): number {
  return keys.filter((k) => before(k) !== after(k)).length / keys.length;
}

// ---- Bloom filter --------------------------------------------------------------------------------------------------
export class BloomFilter {
  readonly m: number;
  readonly k: number;
  #bits: Uint8Array;
  constructor(nExpected: number, bitsPerKey: number) {
    this.m = Math.max(8, Math.floor(nExpected * bitsPerKey));
    this.k = Math.max(1, Math.round(bitsPerKey * Math.LN2));
    this.#bits = new Uint8Array(Math.ceil(this.m / 8));
  }
  #positions(key: string): number[] {
    const d = createHash("sha256").update(key).digest();
    const h1 = d.readBigUInt64BE(0);
    const h2 = d.readBigUInt64BE(8) | 1n;
    const m = BigInt(this.m);
    return Array.from({ length: this.k }, (_, i) => Number((h1 + BigInt(i) * h2) % m));
  }
  add(key: string): void {
    for (const p of this.#positions(key)) this.#bits[p >> 3]! |= 1 << (p & 7);
  }
  has(key: string): boolean {
    return this.#positions(key).every((p) => (this.#bits[p >> 3]! & (1 << (p & 7))) !== 0);
  }
}
export const theoreticalFpr = (n: number, m: number, k: number): number => (1 - Math.exp((-k * n) / m)) ** k;

// ---- Paginação: offset contra cursor, num feed do mais novo para o mais antigo -------------------------------------------------
export class Feed {
  ids: number[] = []; // sempre em ordem decrescente
  constructor(n: number) {
    for (let i = n; i >= 1; i--) this.ids.push(i);
  }
  insertNewest(count: number): void {
    const top = this.ids[0] ?? 0;
    for (let i = 0; i < count; i++) this.ids.unshift(top + i + 1);
  }
  deleteNewest(count: number): void {
    this.ids.splice(0, count);
  }
  pageOffset(offset: number, size: number): number[] {
    return this.ids.slice(offset, offset + size);
  }
  pageCursor(before: number | null, size: number): number[] {
    // primeiro id menor que o cursor: busca binária no vetor decrescente
    let lo = 0;
    let hi = this.ids.length;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (before !== null && this.ids[mid]! >= before) lo = mid + 1;
      else hi = mid;
    }
    return this.ids.slice(lo, lo + size);
  }
}
export function readFeed(feed: Feed, size: number, mutate: (f: Feed) => void, useCursor: boolean): number[] {
  const seen: number[] = [];
  let page = 0;
  let last: number | null = null;
  for (;;) {
    const ids: number[] = useCursor ? feed.pageCursor(last, size) : feed.pageOffset(page * size, size);
    if (ids.length === 0) return seen;
    seen.push(...ids);
    last = ids[ids.length - 1]!;
    page++;
    mutate(feed);
  }
}

// ---- Snowflake (41 bits de tempo, 10 de worker, 12 de sequência) ------------------------------------------------------------------------
export const EPOCH_MS = 1_704_067_200_000n;
export class Snowflake {
  #worker: bigint;
  #clock: () => bigint;
  #last = -1n;
  #seq = 0n;
  constructor(worker: number, clock: () => bigint = () => BigInt(Date.now())) {
    if (worker < 0 || worker >= 1024) throw new Error("worker fora de 0..1023");
    this.#worker = BigInt(worker);
    this.#clock = clock;
  }
  next(): bigint {
    let now = this.#clock();
    if (now < this.#last) throw new Error("relógio voltou"); // em JS não bloqueamos a thread esperando
    if (now === this.#last) {
      this.#seq = (this.#seq + 1n) & 4095n;
      if (this.#seq === 0n) {
        while (now <= this.#last) now = this.#clock(); // sequência esgotada: espera o próximo ms
      }
    } else {
      this.#seq = 0n;
    }
    this.#last = now;
    return ((now - EPOCH_MS) << 22n) | (this.#worker << 12n) | this.#seq;
  }
}
