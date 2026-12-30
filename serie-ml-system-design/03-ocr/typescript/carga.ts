// Gerador de carga: envia arquivos (PNG, JPEG, PDF) a um servidor com fila e mede vazao e latencia ate a conclusao.
// Uso: node --experimental-strip-types carga.ts <url> <pasta> <conexoes> <total_de_arquivos>
// Cada conexao faz POST /jobs (o servidor responde 202 com o id) e depois GET /jobs/<id>?wait=1 ate vir o resultado.
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { dividir, recuoMs, resumir, tipoMime } from "./estatistica.ts";

const [url, pasta, conns, total] = [process.argv[2]!, process.argv[3]!, Number(process.argv[4]), Number(process.argv[5])];
const nomes = readdirSync(pasta).filter((n) => /\.(png|jpe?g|pdf)$/i.test(n)).sort();
if (nomes.length === 0) throw new Error("pasta sem arquivos");
const corpos = nomes.map((n) => ({ nome: n, mime: tipoMime(n), dados: readFileSync(join(pasta, n)) }));
const lat: number[] = [];
let paginas = 0;
let erros = 0;
let rejeicoes = 0;
let proximo = 0;

async function conexao(qtd: number): Promise<void> {
  for (let i = 0; i < qtd; i++) {
    const arq = corpos[proximo++ % corpos.length]!;
    const t0 = performance.now();
    try {
      let id = "";
      for (let tentativa = 0; ; tentativa++) {
        const r = await fetch(`${url}/jobs`, { method: "POST", headers: { "Content-Type": arq.mime, "X-Nome": arq.nome }, body: arq.dados });
        if (r.status === 429) {
          rejeicoes++;
          await new Promise((ok) => setTimeout(ok, recuoMs(tentativa)));
          continue;
        }
        id = ((await r.json()) as { id: string }).id;
        break;
      }
      for (;;) {
        const s = await fetch(`${url}/jobs/${id}?wait=1`);
        const j = (await s.json()) as { status: string; paginas?: number };
        if (j.status === "pronto") {
          paginas += j.paginas ?? 0;
          break;
        }
        if (j.status === "erro") throw new Error("job com erro");
      }
      lat.push(performance.now() - t0);
    } catch {
      erros++;
    }
  }
}

const inicio = performance.now();
await Promise.all(dividir(total, conns).map(conexao));
const dur = (performance.now() - inicio) / 1000;
console.log(JSON.stringify(resumir(lat, paginas, erros, dur, rejeicoes)));
