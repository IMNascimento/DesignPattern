// Observer e Mediator: reagir a eventos sem acoplar os participantes.

// ------------------------------------------------------------------- Observer
export type Observer<E> = (event: E) => void;

export class Subject<E> {
  protected observers: Observer<E>[] = [];

  // Devolver a função de cancelamento evita guardar a referência só para remover depois.
  attach(fn: Observer<E>): () => void {
    this.observers.push(fn);
    return () => this.detach(fn);
  }

  detach(fn: Observer<E>): void {
    const i = this.observers.indexOf(fn);
    if (i >= 0) this.observers.splice(i, 1);
  }

  // Versão ingênua: itera a própria lista, e uma remoção durante o aviso pula um observador.
  notify(event: E): void {
    for (const fn of this.observers) fn(event);
  }
}

export class SafeSubject<E> extends Subject<E> {
  override notify(event: E): void {
    for (const fn of [...this.observers]) fn(event);
  }
}

export class RobustSubject<E> extends SafeSubject<E> {
  notifyRobust(event: E): Error[] {
    const errors: Error[] = [];
    for (const fn of [...this.observers]) {
      try {
        fn(event);
      } catch (e) {
        errors.push(e as Error);
      }
    }
    return errors;
  }
}

// Observadores fracos com WeakRef: o assunto não mantém o objeto vivo.
export class WeakSubject {
  private refs: WeakRef<{ onEvent(event: string): void }>[] = [];
  attach(obj: { onEvent(event: string): void }): void {
    this.refs.push(new WeakRef(obj));
  }
  notify(event: string): number {
    let delivered = 0;
    this.refs = this.refs.filter((r) => {
      const obj = r.deref();
      if (obj === undefined) return false;
      obj.onEvent(event);
      delivered += 1;
      return true;
    });
    return delivered;
  }
}

// ------------------------------------------------------------------- Mediator
export class ChatRoom {
  private readonly users = new Map<string, User>();
  readonly muted = new Set<string>();

  join(user: User): void {
    this.users.set(user.name, user);
    user.room = this;
  }

  send(sender: User, text: string, to?: string): number {
    if (this.muted.has(sender.name)) return 0;
    const targets = to ? [this.users.get(to) as User] : [...this.users.values()].filter((u) => u !== sender);
    for (const u of targets) u.receive(sender.name, text);
    return targets.length;
  }
}

export class User {
  readonly name: string;
  room: ChatRoom | null = null;
  readonly inbox: [string, string][] = [];
  constructor(name: string) { this.name = name; }
  say(text: string, to?: string): number { return (this.room as ChatRoom).send(this, text, to); }
  receive(sender: string, text: string): void { this.inbox.push([sender, text]); }
}
