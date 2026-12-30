// Gerador de carga: envia N jobs ao servidor (servidor.py), com no máximo C em voo, e mede
// vazão (horas de áudio por hora de relógio) e latência até a conclusão.
// Uso: node --experimental-strip-types carga.ts <url> <arquivo> <jobs> <concorrencia> [duracaoDoJobS]
import { resumir, type Resultado } from "./estatisticas.ts";

const [url, arquivo, njobs, conc] = [process.argv[2]!, process.argv[3]!, Number(process.argv[4]), Number(process.argv[5])];
const dur = process.argv[6] ? Number(process.argv[6]) : undefined;
const resultados: Resultado[] = [];
let proximo = 0;

const dormir = (ms: number) => new Promise((r) => setTimeout(r, ms));

async function umJob(id: number): Promise<void> {
  const enviado = performance.now();
  const r = await fetch(`${url}/jobs`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ caminho: arquivo, dur }) });
  if (r.status === 429) {
    resultados.push({ id, enviado_ms: enviado, concluido_ms: null, estado: "rejeitado", audio_s: 0 });
    return;
  }
  const { id: jid } = (await r.json()) as { id: number };
  for (;;) {
    const s = (await (await fetch(`${url}/jobs/${jid}`)).json()) as { estado: string; audio_s?: number };
    if (s.estado === "pronto" || s.estado === "erro") {
      resultados.push({ id, enviado_ms: enviado, concluido_ms: performance.now(), estado: s.estado, audio_s: s.audio_s ?? 0 });
      return;
    }
    await dormir(100);
  }
}

async function trabalhador(): Promise<void> {
  while (proximo < njobs) await umJob(proximo++);
}

const t0 = performance.now();
await Promise.all(Array.from({ length: conc }, trabalhador));
console.log(JSON.stringify(resumir(resultados, (performance.now() - t0) / 1000)));
