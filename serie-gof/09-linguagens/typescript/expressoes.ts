// Interpreter e Visitor no mesmo domínio: expressões aritméticas.

// ------------------------------------------------------------------ Interpreter
export type Env = Record<string, number>;

export interface Expr {
  eval(env: Env): number;
  accept<R>(v: Visitor<R>): R;
}

export class Num implements Expr {
  readonly value: number;
  constructor(value: number) { this.value = value; }
  eval(): number { return this.value; }
  accept<R>(v: Visitor<R>): R { return v.visitNum(this); }
}
export class Var implements Expr {
  readonly name: string;
  constructor(name: string) { this.name = name; }
  eval(env: Env): number { return env[this.name] as number; }
  accept<R>(v: Visitor<R>): R { return v.visitVar(this); }
}
export class Neg implements Expr {
  readonly operand: Expr;
  constructor(operand: Expr) { this.operand = operand; }
  eval(env: Env): number { return -this.operand.eval(env); }
  accept<R>(v: Visitor<R>): R { return v.visitNeg(this); }
}
export class Add implements Expr {
  readonly left: Expr;
  readonly right: Expr;
  constructor(left: Expr, right: Expr) { this.left = left; this.right = right; }
  eval(env: Env): number { return this.left.eval(env) + this.right.eval(env); }
  accept<R>(v: Visitor<R>): R { return v.visitAdd(this); }
}
export class Mul implements Expr {
  readonly left: Expr;
  readonly right: Expr;
  constructor(left: Expr, right: Expr) { this.left = left; this.right = right; }
  eval(env: Env): number { return this.left.eval(env) * this.right.eval(env); }
  accept<R>(v: Visitor<R>): R { return v.visitMul(this); }
}

// Parser: expr := term ('+' term)* ; term := factor ('*' factor)*
type Token = { kind: "num" | "name" | "op"; text: string };

export function tokenize(src: string): Token[] {
  const out: Token[] = [];
  for (const m of src.matchAll(/\s*(?:(\d+(?:\.\d+)?)|([A-Za-z_]\w*)|(\S))/g)) {
    if (m[1]) out.push({ kind: "num", text: m[1] });
    else if (m[2]) out.push({ kind: "name", text: m[2] });
    else if (m[3]) out.push({ kind: "op", text: m[3] });
  }
  return out;
}

class Parser {
  private readonly tokens: Token[];
  private pos = 0;
  constructor(src: string) { this.tokens = tokenize(src); }
  private peek(): Token | undefined { return this.tokens[this.pos]; }
  private take(): Token | undefined { return this.tokens[this.pos++]; }
  private isOp(t: Token | undefined, op: string): boolean { return t?.kind === "op" && t.text === op; }

  parse(): Expr {
    const node = this.expr();
    if (this.pos !== this.tokens.length) throw new SyntaxError(`sobrou texto: ${this.peek()?.text}`);
    return node;
  }
  private expr(): Expr {
    let node = this.term();
    while (this.isOp(this.peek(), "+")) { this.take(); node = new Add(node, this.term()); }
    return node;
  }
  private term(): Expr {
    let node = this.factor();
    while (this.isOp(this.peek(), "*")) { this.take(); node = new Mul(node, this.factor()); }
    return node;
  }
  private factor(): Expr {
    const t = this.take();
    if (t?.kind === "num") return new Num(Number(t.text));
    if (t?.kind === "name") return new Var(t.text);
    if (this.isOp(t, "-")) return new Neg(this.factor());
    if (this.isOp(t, "(")) {
      const node = this.expr();
      if (!this.isOp(this.take(), ")")) throw new SyntaxError("faltou ')'");
      return node;
    }
    throw new SyntaxError(`token inesperado: ${t?.text}`);
  }
}
export function parse(src: string): Expr { return new Parser(src).parse(); }

// ---------------------------------------------------------------------- Visitor
export interface Visitor<R> {
  visitNum(n: Num): R;
  visitVar(n: Var): R;
  visitNeg(n: Neg): R;
  visitAdd(n: Add): R;
  visitMul(n: Mul): R;
}

export class EvalVisitor implements Visitor<number> {
  private readonly env: Env;
  constructor(env: Env) { this.env = env; }
  visitNum(n: Num): number { return n.value; }
  visitVar(n: Var): number { return this.env[n.name] as number; }
  visitNeg(n: Neg): number { return -n.operand.accept(this); }
  visitAdd(n: Add): number { return n.left.accept(this) + n.right.accept(this); }
  visitMul(n: Mul): number { return n.left.accept(this) * n.right.accept(this); }
}

export class PrintVisitor implements Visitor<string> {
  visitNum(n: Num): string { return String(n.value); }
  visitVar(n: Var): string { return n.name; }
  visitNeg(n: Neg): string { return `-${n.operand.accept(this)}`; }
  visitAdd(n: Add): string { return `(${n.left.accept(this)} + ${n.right.accept(this)})`; }
  visitMul(n: Mul): string { return `(${n.left.accept(this)} * ${n.right.accept(this)})`; }
}

export class SimplifyVisitor implements Visitor<Expr> {
  visitNum(n: Num): Expr { return n; }
  visitVar(n: Var): Expr { return n; }
  visitNeg(n: Neg): Expr {
    const o = n.operand.accept(this);
    return o instanceof Num ? new Num(-o.value) : new Neg(o);
  }
  visitAdd(n: Add): Expr {
    const l = n.left.accept(this), r = n.right.accept(this);
    if (l instanceof Num && r instanceof Num) return new Num(l.value + r.value);
    if (l instanceof Num && l.value === 0) return r;
    if (r instanceof Num && r.value === 0) return l;
    return new Add(l, r);
  }
  visitMul(n: Mul): Expr {
    const l = n.left.accept(this), r = n.right.accept(this);
    if (l instanceof Num && r instanceof Num) return new Num(l.value * r.value);
    if ((l instanceof Num && l.value === 0) || (r instanceof Num && r.value === 0)) return new Num(0);
    if (l instanceof Num && l.value === 1) return r;
    if (r instanceof Num && r.value === 1) return l;
    return new Mul(l, r);
  }
}

export class CountVisitor implements Visitor<number> {
  visitNum(): number { return 1; }
  visitVar(): number { return 1; }
  visitNeg(n: Neg): number { return 1 + n.operand.accept(this); }
  visitAdd(n: Add): number { return 1 + n.left.accept(this) + n.right.accept(this); }
  visitMul(n: Mul): number { return 1 + n.left.accept(this) + n.right.accept(this); }
}

// Em TypeScript, uma união discriminada com `switch` faz o papel do Visitor sem accept,
// e o compilador avisa se faltar um caso.
export type Tree =
  | { kind: "num"; value: number }
  | { kind: "var"; name: string }
  | { kind: "neg"; operand: Tree }
  | { kind: "add"; left: Tree; right: Tree }
  | { kind: "mul"; left: Tree; right: Tree };

export function evalTree(t: Tree, env: Env): number {
  switch (t.kind) {
    case "num": return t.value;
    case "var": return env[t.name] as number;
    case "neg": return -evalTree(t.operand, env);
    case "add": return evalTree(t.left, env) + evalTree(t.right, env);
    case "mul": return evalTree(t.left, env) * evalTree(t.right, env);
  }
}
