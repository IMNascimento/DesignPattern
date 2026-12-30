// Artigo 4 da série de arquitetura (TypeScript): o mesmo pipeline com geradores, com arrays e fundido.

export function* genLines(n: number, badEvery = 0): Generator<string> {
  for (let i = 0; i < n; i++) {
    if (badEvery && i % badEvery === badEvery - 1) yield `u${i % 50};sku${i % 10};abc;${100 + (i % 7)}`;
    else yield `u${i % 50};sku${i % 10};${1 + (i % 5)};${100 + (i % 7)}`;
  }
}

type Row = [string, string, number, number];

export function* parse(lines: Iterable<string>, dead?: string[]): Generator<Row> {
  for (const ln of lines) {
    const [u, sku, q, p] = ln.split(";");
    const qn = Number(q);
    const pn = Number(p);
    if (!Number.isInteger(qn) || !Number.isInteger(pn)) {
      if (!dead) throw new Error(`bad line: ${ln}`);
      dead.push(ln);
      continue;
    }
    yield [u!, sku!, qn, pn];
  }
}
export function* validate(rows: Iterable<Row>): Generator<Row> {
  for (const r of rows) if (r[2] > 0 && r[3] >= 0) yield r;
}
export function* enrich(rows: Iterable<Row>): Generator<[string, string, number]> {
  for (const [u, sku, q, p] of rows) yield [u, sku, q * p];
}
export function aggregate(rows: Iterable<[string, string, number]>): Map<string, number> {
  const out = new Map<string, number>();
  for (const [u, , total] of rows) out.set(u, (out.get(u) ?? 0) + total);
  return out;
}

export const runGenerators = (lines: Iterable<string>, dead?: string[]) => aggregate(enrich(validate(parse(lines, dead))));

// Etapas materializadas: cada filtro devolve um array inteiro.
export function runArrays(lines: Iterable<string>, dead?: string[]): Map<string, number> {
  const parsed = [...parse(lines, dead)];
  const valid = [...validate(parsed)];
  const enriched = [...enrich(valid)];
  return aggregate(enriched);
}
