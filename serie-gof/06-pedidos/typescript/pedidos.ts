// Chain of Responsibility, Command e Memento: o pedido vira objeto.

// ------------------------------------------------------ Chain of Responsibility
export interface Request { ip: string; user: string | null; body: string }
export interface Response { status: number; message: string }
const ok: Response = { status: 200, message: "ok" };

export abstract class Handler {
  private next: Handler | null = null;
  then(nxt: Handler): Handler { this.next = nxt; return nxt; }
  handle(req: Request): Response {
    const rejection = this.check(req);
    if (rejection !== null) return rejection;
    return this.next ? this.next.handle(req) : ok;
  }
  protected abstract check(req: Request): Response | null;
}

export class AuthHandler extends Handler {
  protected check(req: Request): Response | null {
    return req.user ? null : { status: 401, message: "não autenticado" };
  }
}
export class RateLimitHandler extends Handler {
  readonly seen = new Map<string, number>();
  readonly limit: number;
  constructor(limit: number) { super(); this.limit = limit; }
  protected check(req: Request): Response | null {
    const n = (this.seen.get(req.ip) ?? 0) + 1;
    this.seen.set(req.ip, n);
    return n > this.limit ? { status: 429, message: "muitas requisições" } : null;
  }
}
export class ValidationHandler extends Handler {
  protected check(req: Request): Response | null {
    return req.body.trim() ? null : { status: 422, message: "corpo vazio" };
  }
}
export function classicChain(limit = 3): Handler {
  const auth = new AuthHandler();
  auth.then(new RateLimitHandler(limit)).then(new ValidationHandler());
  return auth;
}

// Versão "middleware", como o Express e o Django: cada camada embrulha a próxima.
export type View = (req: Request) => Response;
export type Middleware = (next: View) => View;
export const authMw: Middleware = (next) => (req) => (req.user ? next(req) : { status: 401, message: "não autenticado" });
export const validationMw: Middleware = (next) => (req) => (req.body.trim() ? next(req) : { status: 422, message: "corpo vazio" });
export function rateMw(limit: number): Middleware {
  const seen = new Map<string, number>();
  return (next) => (req) => {
    const n = (seen.get(req.ip) ?? 0) + 1;
    seen.set(req.ip, n);
    return n > limit ? { status: 429, message: "muitas requisições" } : next(req);
  };
}
export function buildMiddleware(mws: Middleware[], final: View): View {
  let handler = final;
  for (const mw of [...mws].reverse()) handler = mw(handler); // o primeiro da lista fica por fora
  return handler;
}
export const finalView: View = () => ok;

// ---------------------------------------------------------------------- Command
export class Document {
  lines: string[];
  constructor(lines: string[] = []) { this.lines = [...lines]; }
  save(): readonly string[] { return [...this.lines]; } // Memento: cápsula com o estado
  restore(snapshot: readonly string[]): void { this.lines = [...snapshot]; }
}

export interface Command {
  do(doc: Document): void;
  undo(doc: Document): void;
}

export class InsertLine implements Command {
  private readonly index: number;
  private readonly text: string;
  constructor(index: number, text: string) { this.index = index; this.text = text; }
  do(doc: Document): void { doc.lines.splice(this.index, 0, this.text); }
  undo(doc: Document): void { doc.lines.splice(this.index, 1); }
}

export class DeleteLine implements Command {
  private readonly index: number;
  private old: string | undefined;
  constructor(index: number) { this.index = index; }
  do(doc: Document): void { this.old = doc.lines.splice(this.index, 1)[0]; }
  undo(doc: Document): void { doc.lines.splice(this.index, 0, this.old as string); }
}

export class ReplaceLine implements Command {
  private readonly index: number;
  private readonly text: string;
  private old: string | undefined;
  constructor(index: number, text: string) { this.index = index; this.text = text; }
  do(doc: Document): void { this.old = doc.lines[this.index]; doc.lines[this.index] = this.text; }
  undo(doc: Document): void { doc.lines[this.index] = this.old as string; }
}

export class Macro implements Command {
  private readonly commands: Command[];
  constructor(commands: Command[]) { this.commands = commands; }
  do(doc: Document): void { for (const c of this.commands) c.do(doc); }
  undo(doc: Document): void { for (const c of [...this.commands].reverse()) c.undo(doc); }
}

export class CommandHistory {
  private done: Command[] = [];
  private undone: Command[] = [];
  readonly doc: Document;
  constructor(doc: Document) { this.doc = doc; }
  execute(cmd: Command): void { cmd.do(this.doc); this.done.push(cmd); this.undone = []; }
  undo(): boolean {
    const cmd = this.done.pop();
    if (!cmd) return false;
    cmd.undo(this.doc);
    this.undone.push(cmd);
    return true;
  }
  redo(): boolean {
    const cmd = this.undone.pop();
    if (!cmd) return false;
    cmd.do(this.doc);
    this.done.push(cmd);
    return true;
  }
}

// ---------------------------------------------------------------------- Memento
export class SnapshotHistory {
  private done: (readonly string[])[] = [];
  private undone: (readonly string[])[] = [];
  readonly doc: Document;
  constructor(doc: Document) { this.doc = doc; }
  execute(edit: (d: Document) => void): void { this.done.push(this.doc.save()); edit(this.doc); this.undone = []; }
  undo(): boolean {
    const snap = this.done.pop();
    if (!snap) return false;
    this.undone.push(this.doc.save());
    this.doc.restore(snap);
    return true;
  }
  redo(): boolean {
    const snap = this.undone.pop();
    if (!snap) return false;
    this.done.push(this.doc.save());
    this.doc.restore(snap);
    return true;
  }
}
