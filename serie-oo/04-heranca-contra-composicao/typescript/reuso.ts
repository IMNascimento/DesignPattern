// Artigo 4 da série de OO: herança contra composição.

// 1. Classe base frágil
export class BagV1 {
  protected items: unknown[] = [];
  add(x: unknown): void {
    this.items.push(x);
  }
  addAll(xs: unknown[]): void {
    this.items.push(...xs); // versão 1: não chama add
  }
  get size(): number {
    return this.items.length;
  }
}

export class BagV2 extends BagV1 {
  override addAll(xs: unknown[]): void {
    for (const x of xs) this.add(x); // versão 2: passa a chamar add por item
  }
}

export function countingByInheritance(Base: typeof BagV1) {
  return class CountingBag extends Base {
    added = 0;
    override add(x: unknown): void {
      this.added += 1;
      super.add(x);
    }
    override addAll(xs: unknown[]): void {
      this.added += xs.length;
      super.addAll(xs);
    }
  };
}

export class CountingBagByComposition {
  #inner: BagV1;
  added = 0;
  constructor(inner: BagV1) {
    this.#inner = inner;
  }
  add(x: unknown): void {
    this.added += 1;
    this.#inner.add(x);
  }
  addAll(xs: unknown[]): void {
    this.added += xs.length;
    this.#inner.addAll(xs);
  }
  get size(): number {
    return this.#inner.size;
  }
}

// 2. Tipo embutido: em JavaScript o construtor de Map chama o `set` sobrescrito.
// O gancho roda DENTRO do construtor da base, antes de os campos da subclasse existirem:
// `writes = 0` só é executado depois de `super(...)` retornar e apaga o que o gancho contou.
export const hookCalls = { total: 0 };
export class LoggedMap<K, V> extends Map<K, V> {
  writes = 0;
  override set(k: K, v: V): this {
    hookCalls.total += 1;
    this.writes += 1; // dentro do construtor da base, `this.writes` ainda é undefined
    return super.set(k, v);
  }
}

// 3. Herdar de Array vaza toda a interface de Array
export class StackByInheritance<T> extends Array<T> {
  push2(x: T): void {
    this.push(x);
  }
}

export class Stack<T> {
  #items: T[] = [];
  push(x: T): void {
    this.#items.push(x);
  }
  pop(): T | undefined {
    return this.#items.pop();
  }
  peek(): T | undefined {
    return this.#items[this.#items.length - 1];
  }
  get size(): number {
    return this.#items.length;
  }
}
