// Artigo 7 da série de OO: valor, entidade e igualdade (versão em TypeScript).

export class CurrencyMismatch extends Error {}

// Valor: imutável, com `equals` e uma chave estável para usar em Map e Set.
export class Money {
  readonly cents: number;
  readonly currency: string;
  constructor(cents: number, currency = "BRL") {
    if (!Number.isInteger(cents)) throw new TypeError("cents must be an integer");
    if (currency.length !== 3) throw new RangeError("currency must be a 3-letter code");
    this.cents = cents;
    this.currency = currency;
    Object.freeze(this); // `readonly` some na compilação; freeze vale em execução
  }
  plus(o: Money): Money {
    if (o.currency !== this.currency) throw new CurrencyMismatch(`${this.currency} + ${o.currency}`);
    return new Money(this.cents + o.cents, this.currency);
  }
  times(k: number): Money {
    return new Money(this.cents * k, this.currency);
  }
  equals(o: unknown): boolean {
    return o instanceof Money && o.cents === this.cents && o.currency === this.currency;
  }
  key(): string {
    return `${this.currency}:${this.cents}`;
  }
}

// Entidade: igual pela identidade.
export class Order {
  readonly id: number;
  status: string;
  #items: Money[] = [];
  constructor(id: number, status = "new") {
    this.id = id;
    this.status = status;
  }
  add(price: Money): void {
    this.#items.push(price);
  }
  total(): Money {
    return this.#items.reduce((t, m) => t.plus(m), new Money(0));
  }
  equals(o: unknown): boolean {
    return o instanceof Order && o.id === this.id;
  }
}
