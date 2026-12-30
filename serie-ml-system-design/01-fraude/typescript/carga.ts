// Gerador de carga em TypeScript: C conexões simultâneas, cada uma enviando requisições em sequência por D segundos.
// Uso: node --experimental-strip-types carga.ts <url> <conexoes> <segundos>   (imprime um JSON com vazão e percentis)
import { resumir } from "./estatisticas.ts";

const [url, conns, secs] = [process.argv[2]!, Number(process.argv[3]), Number(process.argv[4])];
const body = JSON.stringify({ features: Array.from({ length: 29 }, (_, i) => Math.sin(i) * 0.5) });
const lat: number[] = [];
let errors = 0;
const end = performance.now() + secs * 1000;

async function loop(): Promise<void> {
  while (performance.now() < end) {
    const t0 = performance.now();
    try {
      const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body, signal: AbortSignal.timeout(5000) });
      await r.json();
      lat.push(performance.now() - t0);
    } catch {
      errors++;
    }
  }
}
const start = performance.now();
await Promise.all(Array.from({ length: conns }, loop));
console.log(JSON.stringify(resumir(lat, errors, (performance.now() - start) / 1000)));
