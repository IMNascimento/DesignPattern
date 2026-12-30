// Parte pura do gerador de carga: percentis, resumo e vazao. Sem rede, sem relogio.

export function percentil(ordenado: number[], p: number): number {
  if (ordenado.length === 0) throw new Error("amostra vazia");
  if (p < 0 || p > 1) throw new Error("p fora de [0, 1]");
  // percentil por posicao mais proxima (rank): ceil(p * n), minimo 1
  const idx = Math.max(1, Math.ceil(p * ordenado.length)) - 1;
  return ordenado[idx]!;
}

export interface Resumo {
  arquivos: number;
  paginas: number;
  erros: number;
  rejeicoes_429: number;
  duracao_s: number;
  arquivos_por_s: number;
  paginas_por_s: number;
  paginas_por_min: number;
  p50_ms: number;
  p95_ms: number;
  p99_ms: number;
  max_ms: number;
}

export function resumir(latenciasMs: number[], paginas: number, erros: number, duracaoS: number, rejeicoes = 0): Resumo {
  if (duracaoS <= 0) throw new Error("duracao deve ser positiva");
  const o = [...latenciasMs].sort((a, b) => a - b);
  const vazio = o.length === 0;
  return {
    arquivos: o.length,
    paginas,
    erros,
    rejeicoes_429: rejeicoes,
    duracao_s: duracaoS,
    arquivos_por_s: o.length / duracaoS,
    paginas_por_s: paginas / duracaoS,
    paginas_por_min: (paginas / duracaoS) * 60,
    p50_ms: vazio ? 0 : percentil(o, 0.5),
    p95_ms: vazio ? 0 : percentil(o, 0.95),
    p99_ms: vazio ? 0 : percentil(o, 0.99),
    max_ms: vazio ? 0 : o[o.length - 1]!,
  };
}

/** Distribui `n` itens em `c` conexoes: devolve quantos cada conexao envia (diferem em no maximo 1). */
export function dividir(n: number, c: number): number[] {
  if (c <= 0) throw new Error("conexoes deve ser positivo");
  return Array.from({ length: c }, (_, i) => Math.floor(n / c) + (i < n % c ? 1 : 0));
}

export function tipoMime(nome: string): string {
  const e = nome.toLowerCase().split(".").pop();
  if (e === "png") return "image/png";
  if (e === "jpg" || e === "jpeg") return "image/jpeg";
  if (e === "pdf") return "application/pdf";
  throw new Error(`extensao nao suportada: ${nome}`);
}

/** Espera antes de reenviar depois de um 429: recuo exponencial com teto (base 50 ms, teto 1 s). */
export function recuoMs(tentativa: number): number {
  if (tentativa < 0) throw new Error("tentativa negativa");
  return Math.min(1000, 50 * 2 ** tentativa);
}
