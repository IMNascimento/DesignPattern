// Os três padrões criacionais do artigo, no mesmo domínio: notificações.

// ------------------------------------------------------------ Factory Method
export interface Channel {
  send(to: string, text: string): string;
}

export class EmailChannel implements Channel {
  send(to: string, text: string): string {
    return `email para ${to}: ${text}`;
  }
}

export class SmsChannel implements Channel {
  send(to: string, text: string): string {
    return `sms para ${to}: ${text.slice(0, 160)}`;
  }
}

export abstract class Notifier {
  // O algoritmo é fixo; só a criação do canal varia.
  notify(to: string, text: string): string {
    const channel = this.createChannel(); // o factory method
    return channel.send(to, text);
  }
  protected abstract createChannel(): Channel;
}

export class EmailNotifier extends Notifier {
  protected createChannel(): Channel {
    return new EmailChannel();
  }
}

export class SmsNotifier extends Notifier {
  protected createChannel(): Channel {
    return new SmsChannel();
  }
}

// Variante comum em TypeScript: injetar a função que cria, sem hierarquia.
export class CallableNotifier {
  private readonly createChannel: () => Channel;
  constructor(createChannel: () => Channel) {
    this.createChannel = createChannel;
  }
  notify(to: string, text: string): string {
    return this.createChannel().send(to, text);
  }
}

// ----------------------------------------------------------- Abstract Factory
export interface Sender {
  deliver(to: string, body: string): string;
}
export interface Template {
  render(name: string): string;
}
export interface RateLimiter {
  allow(callsInLastMinute: number): boolean;
}

export interface StackFactory {
  createSender(): Sender;
  createTemplate(): Template;
  createLimiter(): RateLimiter;
}

export class EmailStack implements StackFactory {
  createSender(): Sender {
    return { deliver: (to, body) => `[smtp] ${to}: ${body}` };
  }
  createTemplate(): Template {
    return { render: (name) => `Assunto: Olá, ${name}\n\nCorpo longo em HTML para ${name}.` };
  }
  createLimiter(): RateLimiter {
    return { allow: (calls) => calls < 600 };
  }
}

export class SmsStack implements StackFactory {
  createSender(): Sender {
    return { deliver: (to, body) => `[sms-gateway] ${to}: ${body}` };
  }
  createTemplate(): Template {
    return { render: (name) => `Olá, ${name}!`.slice(0, 160) };
  }
  createLimiter(): RateLimiter {
    return { allow: (calls) => calls < 30 };
  }
}

// Este código não sabe qual família recebeu.
export function sendWelcome(stack: StackFactory, to: string, name: string, callsLastMinute: number): string {
  if (!stack.createLimiter().allow(callsLastMinute)) return "limite excedido";
  const body = stack.createTemplate().render(name);
  return stack.createSender().deliver(to, body);
}

// -------------------------------------------------------------------- Builder
export interface Message {
  readonly to: readonly string[];
  readonly subject: string;
  readonly body: string;
  readonly cc: readonly string[];
  readonly attachments: readonly string[];
  readonly priority: number;
  readonly tags: readonly string[];
}

interface State {
  to: readonly string[];
  cc: readonly string[];
  attachments: readonly string[];
  tags: readonly string[];
  subject: string | null;
  body: string | null;
  priority: number;
}

const EMPTY: State = { to: [], cc: [], attachments: [], tags: [], subject: null, body: null, priority: 3 };

// Versão imutável: cada passo devolve um builder novo (como QuerySet e select()).
export class MessageBuilder {
  private readonly s: State;
  private constructor(s: State) {
    this.s = s;
  }
  static create(): MessageBuilder {
    return new MessageBuilder(EMPTY);
  }
  private with(changes: Partial<State>): MessageBuilder {
    return new MessageBuilder({ ...this.s, ...changes });
  }
  to(address: string) { return this.with({ to: [...this.s.to, address] }); }
  cc(address: string) { return this.with({ cc: [...this.s.cc, address] }); }
  subject(text: string) { return this.with({ subject: text }); }
  body(text: string) { return this.with({ body: text }); }
  attach(path: string) { return this.with({ attachments: [...this.s.attachments, path] }); }
  tag(name: string) { return this.with({ tags: [...this.s.tags, name] }); }
  priority(level: number) { return this.with({ priority: level }); }

  build(): Message {
    const s = this.s;
    if (s.to.length === 0) throw new Error("a mensagem precisa de ao menos um destinatário");
    if (!s.subject || s.body === null) throw new Error("assunto e corpo são obrigatórios");
    if (s.priority < 1 || s.priority > 5) throw new Error("prioridade deve estar entre 1 e 5");
    if (s.attachments.length > 10) throw new Error("no máximo 10 anexos");
    return { ...s, subject: s.subject, body: s.body };
  }
}

// Versão mutável: cada passo muda o próprio objeto e devolve this (como o knex).
export class MutableMessageBuilder {
  private to_: string[] = [];
  private cc_: string[] = [];
  private attachments_: string[] = [];
  private tags_: string[] = [];
  private subject_: string | null = null;
  private body_: string | null = null;
  private priority_ = 3;

  to(address: string) { this.to_.push(address); return this; }
  cc(address: string) { this.cc_.push(address); return this; }
  subject(text: string) { this.subject_ = text; return this; }
  body(text: string) { this.body_ = text; return this; }
  attach(path: string) { this.attachments_.push(path); return this; }
  tag(name: string) { this.tags_.push(name); return this; }
  priority(level: number) { this.priority_ = level; return this; }

  build(): Message {
    if (this.to_.length === 0) throw new Error("a mensagem precisa de ao menos um destinatário");
    if (!this.subject_ || this.body_ === null) throw new Error("assunto e corpo são obrigatórios");
    if (this.priority_ < 1 || this.priority_ > 5) throw new Error("prioridade deve estar entre 1 e 5");
    if (this.attachments_.length > 10) throw new Error("no máximo 10 anexos");
    return {
      to: [...this.to_], subject: this.subject_, body: this.body_, cc: [...this.cc_],
      attachments: [...this.attachments_], priority: this.priority_, tags: [...this.tags_],
    };
  }
}
