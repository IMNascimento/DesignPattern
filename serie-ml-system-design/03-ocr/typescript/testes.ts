// Rodar: node --experimental-strip-types --test testes.ts
import { test } from "node:test";
import assert from "node:assert/strict";
import { dividir, percentil, recuoMs, resumir, tipoMime } from "./estatistica.ts";

test("percentil por posicao", () => {
  const a = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10];
  assert.equal(percentil(a, 0.5), 5);
  assert.equal(percentil(a, 0.95), 10);
  assert.equal(percentil(a, 0), 1);
  assert.equal(percentil(a, 1), 10);
});

test("percentil valida entrada", () => {
  assert.throws(() => percentil([], 0.5));
  assert.throws(() => percentil([1], 1.5));
});

test("resumo calcula vazao em paginas", () => {
  const r = resumir([300, 100, 200, 400], 40, 1, 2);
  assert.equal(r.arquivos, 4);
  assert.equal(r.paginas_por_s, 20);
  assert.equal(r.paginas_por_min, 1200);
  assert.equal(r.arquivos_por_s, 2);
  assert.equal(r.p50_ms, 200);
  assert.equal(r.max_ms, 400);
  assert.equal(r.erros, 1);
});

test("resumo sem amostras", () => {
  const r = resumir([], 0, 3, 1);
  assert.equal(r.p99_ms, 0);
  assert.throws(() => resumir([1], 1, 0, 0));
});

test("dividir distribui sem perder itens", () => {
  const d = dividir(10, 4);
  assert.deepEqual(d, [3, 3, 2, 2]);
  assert.equal(d.reduce((a, b) => a + b, 0), 10);
  assert.throws(() => dividir(1, 0));
});

test("tipo mime", () => {
  assert.equal(tipoMime("a.PNG"), "image/png");
  assert.equal(tipoMime("a.jpg"), "image/jpeg");
  assert.equal(tipoMime("a.pdf"), "application/pdf");
  assert.throws(() => tipoMime("a.txt"));
});

test("recuo exponencial com teto", () => {
  assert.equal(recuoMs(0), 50);
  assert.equal(recuoMs(3), 400);
  assert.equal(recuoMs(10), 1000);
  assert.throws(() => recuoMs(-1));
});

test("resumo guarda as rejeicoes", () => {
  assert.equal(resumir([1], 1, 0, 1, 7).rejeicoes_429, 7);
});
