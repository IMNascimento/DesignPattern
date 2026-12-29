// Adapter, Facade e Bridge no mesmo domínio: pagamentos e pedidos.

// --------------------------------------------------------------------- Adapter
export interface Receipt {
  readonly id: string;
  readonly ok: boolean;
}

// A interface que o nosso sistema espera: valor em centavos, moeda, token do cartão.
export interface PaymentGateway {
  charge(amountCents: number, currency: string, cardToken: string): Receipt;
}

// SDKs de terceiros: não podemos mudá-los e eles não combinam entre si.
export class LegacyBankSdk {
  makePayment(valueReais: number, card: string): { status: string; tx: string } {
    const approved = valueReais <= 1000 && card.startsWith("ok");
    return { status: approved ? "APPROVED" : "DENIED", tx: `LB-${Math.trunc(valueReais * 100)}` };
  }
}

export class ModernPspSdk {
  createCharge(amountMinor: number, cur: string, source: string): { id: string; paid: boolean } {
    if (cur !== cur.toLowerCase()) throw new Error("este SDK exige a moeda em minúsculas");
    return { id: `PSP-${amountMinor}`, paid: amountMinor <= 100_000 && source.startsWith("ok") };
  }
}

export class LegacyBankAdapter implements PaymentGateway {
  private readonly sdk: LegacyBankSdk;
  constructor(sdk: LegacyBankSdk) { this.sdk = sdk; }
  charge(amountCents: number, _currency: string, cardToken: string): Receipt {
    const res = this.sdk.makePayment(amountCents / 100, cardToken); // centavos -> reais
    return { id: res.tx, ok: res.status === "APPROVED" };
  }
}

export class ModernPspAdapter implements PaymentGateway {
  private readonly sdk: ModernPspSdk;
  constructor(sdk: ModernPspSdk) { this.sdk = sdk; }
  charge(amountCents: number, currency: string, cardToken: string): Receipt {
    const ch = this.sdk.createCharge(amountCents, currency.toLowerCase(), cardToken);
    return { id: ch.id, ok: ch.paid };
  }
}

// --------------------------------------------------------------------- Facade
export class Inventory {
  readonly stock: Record<string, number>;
  constructor(stock: Record<string, number>) { this.stock = { ...stock }; }
  reserve(sku: string, qty: number): boolean {
    if ((this.stock[sku] ?? 0) < qty) return false;
    this.stock[sku] = (this.stock[sku] ?? 0) - qty;
    return true;
  }
  release(sku: string, qty: number): void { this.stock[sku] = (this.stock[sku] ?? 0) + qty; }
}

export class Shipping {
  quote(_sku: string, qty: number): number { return 1500 + 200 * qty; }
  create(sku: string, qty: number): string { return `TRK-${sku}-${qty}`; }
}

export class Ledger {
  readonly entries: unknown[][] = [];
  record(...entry: unknown[]): void { this.entries.push(entry); }
}

export class Mailer {
  readonly sent: string[] = [];
  send(to: string, text: string): void { this.sent.push(`${to}: ${text}`); }
}

export interface Order { sku: string; qty: number; unitCents: number; email: string; cardToken: string }
export interface OrderResult { ok: boolean; reason?: string; tracking?: string }

// Uma chamada, cinco subsistemas. A ordem e a compensação ficam aqui, não no cliente.
export class CheckoutFacade {
  private readonly inventory: Inventory;
  private readonly gateway: PaymentGateway;
  private readonly shipping: Shipping;
  private readonly ledger: Ledger;
  private readonly mailer: Mailer;
  constructor(inventory: Inventory, gateway: PaymentGateway, shipping: Shipping, ledger: Ledger, mailer: Mailer) {
    this.inventory = inventory; this.gateway = gateway; this.shipping = shipping;
    this.ledger = ledger; this.mailer = mailer;
  }

  placeOrder(order: Order): OrderResult {
    if (!this.inventory.reserve(order.sku, order.qty)) return { ok: false, reason: "sem estoque" };
    const total = order.unitCents * order.qty + this.shipping.quote(order.sku, order.qty);
    const receipt = this.gateway.charge(total, "BRL", order.cardToken);
    if (!receipt.ok) {
      this.inventory.release(order.sku, order.qty); // compensação: devolve a reserva
      return { ok: false, reason: "pagamento recusado" };
    }
    const tracking = this.shipping.create(order.sku, order.qty);
    this.ledger.record(receipt.id, total, tracking);
    this.mailer.send(order.email, `pedido pago, rastreio ${tracking}`);
    return { ok: true, tracking };
  }
}

// --------------------------------------------------------------------- Bridge
// O lado da implementação: como a mensagem sai.
export interface Channel {
  deliver(to: string, text: string): string;
}
export class EmailChannel implements Channel {
  deliver(to: string, text: string): string { return `[email] ${to}: ${text}`; }
}
export class SmsChannel implements Channel {
  deliver(to: string, text: string): string { return `[sms] ${to}: ${text.slice(0, 60)}`; }
}
export class SlackChannel implements Channel {
  deliver(to: string, text: string): string { return `[slack] #${to}: ${text}`; }
}

// O lado da abstração: o que se quer dizer. Guarda uma ponte para o canal.
export abstract class Notification {
  protected readonly channel: Channel;
  constructor(channel: Channel) { this.channel = channel; }
  abstract send(to: string, subject: string): string;
}
export class Alert extends Notification {
  send(to: string, subject: string): string { return this.channel.deliver(to, `ALERTA: ${subject}`); }
}
export class Report extends Notification {
  send(to: string, subject: string): string { return this.channel.deliver(to, `Relatório diário: ${subject}`); }
}
