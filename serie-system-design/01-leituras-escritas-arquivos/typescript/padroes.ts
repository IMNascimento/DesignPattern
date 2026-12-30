// Artigo 1 de system design (TypeScript): cache-aside com single-flight, sharding com sal e URL assinada.
import { createHash, createHmac, timingSafeEqual } from "node:crypto";

// ---- Cache-aside com LRU --------------------------------------------------------------------------------------------
export class LruCache<V> {
  #map = new Map<string, V>();
  #cap: number;
  hits = 0;
  misses = 0;
  constructor(capacity: number) {
    this.#cap = capacity;
  }
  async get(key: string, loader: (k: string) => Promise<V>): Promise<V> {
    if (this.#map.has(key)) {
      const v = this.#map.get(key)!;
      this.#map.delete(key);
      this.#map.set(key, v); // marca como o mais recente
      this.hits++;
      return v;
    }
    this.misses++;
    const v = await loader(key);
    this.#map.set(key, v);
    if (this.#map.size > this.#cap) this.#map.delete(this.#map.keys().next().value as string);
    return v;
  }
}

// ---- Single-flight: várias requisições, uma carga ---------------------------------------------------------------------
export class SingleFlight<V> {
  #inflight = new Map<string, Promise<V>>();
  async get(key: string, loader: (k: string) => Promise<V>): Promise<V> {
    const existing = this.#inflight.get(key);
    if (existing) return existing;
    const p = loader(key).finally(() => this.#inflight.delete(key));
    this.#inflight.set(key, p);
    return p;
  }
}

// ---- Sharding com chave quente ------------------------------------------------------------------------------------------
function crc32(s: string): number {
  let c: number;
  let crc = 0xffffffff;
  for (const b of Buffer.from(s)) {
    c = (crc ^ b) & 0xff;
    for (let k = 0; k < 8; k++) c = c & 1 ? (c >>> 1) ^ 0xedb88320 : c >>> 1;
    crc = (crc >>> 8) ^ c;
  }
  return (crc ^ 0xffffffff) >>> 0;
}
export const shardOf = (key: string, n: number): number => crc32(key) % n;

export function shardLoads(keys: string[], n: number, salt = 0, hot: Set<string> = new Set()): number[] {
  const loads = new Array<number>(n).fill(0);
  let i = 0;
  for (const k of keys) {
    const key = salt && hot.has(k) ? `${k}#${i++ % salt}` : k;
    loads[shardOf(key, n)]!++;
  }
  return loads;
}
export const imbalance = (loads: number[]): number => Math.max(...loads) / (loads.reduce((a, b) => a + b, 0) / loads.length);

// ---- URL assinada ------------------------------------------------------------------------------------------------------------
export function signUrl(path: string, expiresAt: number, secret: string): string {
  const sig = createHmac("sha256", secret).update(`${path}|${expiresAt}`).digest("hex");
  return `${path}?expires=${expiresAt}&sig=${sig}`;
}
export function verifyUrl(url: string, secret: string, now: number): boolean {
  const [path, query] = url.split("?");
  if (!path || !query) return false;
  const params = new URLSearchParams(query);
  const expires = Number(params.get("expires"));
  const sig = params.get("sig") ?? "";
  const good = createHmac("sha256", secret).update(`${path}|${expires}`).digest("hex");
  if (sig.length !== good.length) return false;
  return timingSafeEqual(Buffer.from(sig), Buffer.from(good)) && now <= expires;
}

// ---- Upload em partes retomável ------------------------------------------------------------------------------------------
export class ChunkStore {
  parts = new Map<number, Buffer>();
  put(index: number, data: Buffer, sha256: string): void {
    if (createHash("sha256").update(data).digest("hex") !== sha256) throw new Error("checksum mismatch");
    this.parts.set(index, data);
  }
  missing(total: number): number[] {
    return Array.from({ length: total }, (_, i) => i).filter((i) => !this.parts.has(i));
  }
  assemble(total: number): Buffer {
    return Buffer.concat(Array.from({ length: total }, (_, i) => this.parts.get(i)!));
  }
}
export function uploadResumable(data: Buffer, partSize: number, failAtByte: number | null, srv: ChunkStore): number {
  const parts: Buffer[] = [];
  for (let i = 0; i < data.length; i += partSize) parts.push(data.subarray(i, i + partSize));
  let sent = 0;
  for (const [i, p] of parts.entries()) {
    if (failAtByte !== null && sent + p.length > failAtByte) {
      sent += Math.max(0, failAtByte - sent);
      break;
    }
    srv.put(i, p, createHash("sha256").update(p).digest("hex"));
    sent += p.length;
  }
  for (const i of srv.missing(parts.length)) {
    const p = parts[i]!;
    srv.put(i, p, createHash("sha256").update(p).digest("hex"));
    sent += p.length;
  }
  return sent;
}
