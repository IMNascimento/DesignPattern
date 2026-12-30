// Artigo 5 da série de OO: polimorfismo (subtipo, paramétrico e ad hoc) e Liskov.

// Contrato de Notifier.send(to, text):
//   pré: to não vazio; text não vazio, até 1000 caracteres
//   pós: devolve um id (string não vazia); lança RangeError só se a pré-condição falhar
export interface Notifier {
  send(to: string, text: string): string;
}

function check(to: string, text: string): void {
  if (!to || !text || text.length > 1000) throw new RangeError("invalid arguments");
}

export class EmailNotifier implements Notifier {
  sent: Array<[string, string]> = [];
  send(to: string, text: string): string {
    check(to, text);
    this.sent.push([to, text]);
    return `email-${this.sent.length}`;
  }
}

export class SmsNotifier implements Notifier {
  parts = 0;
  send(to: string, text: string): string {
    check(to, text);
    this.parts += Math.ceil(text.length / 160);
    return `sms-${this.parts}`;
  }
}

export class StrictSms extends SmsNotifier {
  override send(to: string, text: string): string {
    if (text.length > 160) throw new RangeError("sms too long"); // reforça a pré-condição
    return super.send(to, text);
  }
}

export class SilentNotifier implements Notifier {
  send(to: string, text: string): string {
    check(to, text);
    return undefined as unknown as string; // enfraquece a pós-condição; o tipo não pega o cast
  }
}

export function broadcast(ns: readonly Notifier[], to: string, text: string): string[] {
  return ns.map((n) => n.send(to, text));
}

export function checkContract(make: () => Notifier): string[] {
  const n = make();
  const bad: string[] = [];
  for (const text of ["oi", "x".repeat(160), "x".repeat(161), "x".repeat(1000)]) {
    try {
      const r = n.send("ana", text);
      if (typeof r !== "string" || r === "") bad.push(`não devolveu id para texto de ${text.length} caracteres`);
    } catch (e) {
      if (!(e instanceof RangeError)) throw e;
      bad.push(`recusou texto válido de ${text.length} caracteres`);
    }
  }
  for (const [to, text] of [["", "oi"], ["ana", ""], ["ana", "x".repeat(1001)]] as const) {
    try {
      n.send(to, text);
      bad.push("aceitou entrada inválida");
    } catch (e) {
      if (!(e instanceof RangeError)) throw e;
    }
  }
  return bad;
}

// Paramétrico: o compilador checa o tipo; em execução os genéricos são apagados.
export class Box<T> {
  #value: T;
  constructor(value: T) {
    this.#value = value;
  }
  get(): T {
    return this.#value;
  }
  map<U>(f: (v: T) => U): Box<U> {
    return new Box(f(this.#value));
  }
}

export function first<T>(xs: readonly T[]): T {
  if (xs.length === 0) throw new RangeError("empty");
  return xs[0] as T;
}

// Ad hoc: sobrecarga é só tipagem; a implementação é uma função com `typeof`.
export function kind(x: number): "number";
export function kind(x: string): "string";
export function kind(x: unknown[]): "array";
export function kind(x: unknown): "other";
export function kind(x: unknown): string {
  if (typeof x === "number") return "number";
  if (typeof x === "string") return "string";
  if (Array.isArray(x)) return "array";
  return "other";
}
