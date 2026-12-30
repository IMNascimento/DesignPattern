// Parte pura do gerador de carga: percentis e resumo. Testável sem rede.
export function percentil(ordenado: number[], p: number): number {
  if (ordenado.length === 0) throw new RangeError("lista vazia");
  return ordenado[Math.min(ordenado.length - 1, Math.floor(ordenado.length * p))]!;
}

export interface Resumo { requisicoes: number; erros: number; rps: number; p50_ms: number; p95_ms: number; p99_ms: number }

export function resumir(latencias: number[], erros: number, duracaoS: number): Resumo {
  const l = [...latencias].sort((a, b) => a - b);
  return { requisicoes: l.length, erros, rps: l.length / duracaoS, p50_ms: percentil(l, 0.5), p95_ms: percentil(l, 0.95), p99_ms: percentil(l, 0.99) };
}
