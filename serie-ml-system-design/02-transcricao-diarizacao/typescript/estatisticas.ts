// Parte pura do gerador de carga: percentis, resumo e contagem. Testável sem rede.
export function percentil(ordenado: number[], p: number): number {
  if (ordenado.length === 0) throw new RangeError("lista vazia");
  const k = (ordenado.length - 1) * p;
  const a = Math.floor(k);
  const b = Math.ceil(k);
  return ordenado[a]! + (ordenado[b]! - ordenado[a]!) * (k - a);
}

export interface Resultado { id: number; enviado_ms: number; concluido_ms: number | null; estado: "pronto" | "erro" | "rejeitado"; audio_s: number }

export interface Resumo {
  enviados: number; prontos: number; erros: number; rejeitados: number;
  horas_audio_por_hora: number; jobs_por_s: number; p50_s: number; p95_s: number; p99_s: number;
}

/** Resume uma carga: vazão (horas de áudio por hora de relógio) e latência até a conclusão (s). */
export function resumir(rs: Resultado[], duracaoS: number): Resumo {
  const prontos = rs.filter((r) => r.estado === "pronto" && r.concluido_ms !== null);
  const lat = prontos.map((r) => (r.concluido_ms! - r.enviado_ms) / 1000).sort((a, b) => a - b);
  const audio = prontos.reduce((s, r) => s + r.audio_s, 0);
  const vazio = lat.length === 0;
  return {
    enviados: rs.length,
    prontos: prontos.length,
    erros: rs.filter((r) => r.estado === "erro").length,
    rejeitados: rs.filter((r) => r.estado === "rejeitado").length,
    horas_audio_por_hora: audio / duracaoS,
    jobs_por_s: prontos.length / duracaoS,
    p50_s: vazio ? 0 : percentil(lat, 0.5),
    p95_s: vazio ? 0 : percentil(lat, 0.95),
    p99_s: vazio ? 0 : percentil(lat, 0.99),
  };
}
