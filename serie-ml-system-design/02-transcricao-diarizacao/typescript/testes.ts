import assert from "node:assert/strict";
import { percentil, resumir, type Resultado } from "./estatisticas.ts";

// percentil por interpolação linear (mesma definição do Python)
const l = Array.from({ length: 101 }, (_, i) => i); // 0..100
assert.equal(percentil(l, 0.5), 50);
assert.equal(percentil(l, 0.99), 99);
assert.equal(percentil([10, 20], 0.5), 15);
assert.throws(() => percentil([], 0.5), RangeError);

// resumo: 3 prontos (60 s de áudio cada), 1 erro, 1 rejeitado, em 90 s de relógio
const rs: Resultado[] = [
  { id: 0, enviado_ms: 0, concluido_ms: 10_000, estado: "pronto", audio_s: 60 },
  { id: 1, enviado_ms: 0, concluido_ms: 20_000, estado: "pronto", audio_s: 60 },
  { id: 2, enviado_ms: 0, concluido_ms: 30_000, estado: "pronto", audio_s: 60 },
  { id: 3, enviado_ms: 0, concluido_ms: 5_000, estado: "erro", audio_s: 0 },
  { id: 4, enviado_ms: 0, concluido_ms: null, estado: "rejeitado", audio_s: 0 },
];
const r = resumir(rs, 90);
assert.deepEqual([r.enviados, r.prontos, r.erros, r.rejeitados], [5, 3, 1, 1]);
assert.equal(r.horas_audio_por_hora, 2); // 180 s de áudio em 90 s
assert.equal(r.p50_s, 20);
assert.equal(resumir([], 10).p95_s, 0);
console.log("OK");
