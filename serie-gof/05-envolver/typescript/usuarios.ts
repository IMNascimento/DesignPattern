// Decorator e Proxy no mesmo domínio: um repositório de usuários.

export interface User { id: number; name: string }
export interface UserRepo {
  get(userId: number): User;
}

export class SlowRepo implements UserRepo {
  calls = 0;
  get(userId: number): User {
    this.calls += 1;
    return { id: userId, name: `user${userId}` };
  }
}

export class FlakyRepo implements UserRepo {
  calls = 0;
  readonly failTimes: number;
  constructor(failTimes: number) { this.failTimes = failTimes; }
  get(userId: number): User {
    this.calls += 1;
    if (this.calls <= this.failTimes) throw new Error("falha transitória");
    return { id: userId, name: `user${userId}` };
  }
}

// ------------------------------------------------------------------ Decorator
export class LoggingRepo implements UserRepo {
  private readonly inner: UserRepo;
  private readonly log: string[];
  constructor(inner: UserRepo, log: string[]) { this.inner = inner; this.log = log; }
  get(userId: number): User {
    this.log.push(`get(${userId})`);
    return this.inner.get(userId);
  }
}

export class CachingRepo implements UserRepo {
  private readonly inner: UserRepo;
  private readonly cache = new Map<number, User>();
  constructor(inner: UserRepo) { this.inner = inner; }
  get(userId: number): User {
    let hit = this.cache.get(userId);
    if (hit === undefined) {
      hit = this.inner.get(userId);
      this.cache.set(userId, hit);
    }
    return hit;
  }
}

export class RetryRepo implements UserRepo {
  private readonly inner: UserRepo;
  private readonly attempts: number;
  constructor(inner: UserRepo, attempts = 3) { this.inner = inner; this.attempts = attempts; }
  get(userId: number): User {
    let last: unknown;
    for (let i = 0; i < this.attempts; i++) {
      try {
        return this.inner.get(userId);
      } catch (e) {
        last = e;
      }
    }
    throw last;
  }
}

// O decorator de função: a mesma ideia sem classe.
export function cached<A, R>(fn: (arg: A) => R): (arg: A) => R {
  const store = new Map<A, R>();
  return (arg: A): R => {
    if (!store.has(arg)) store.set(arg, fn(arg));
    return store.get(arg) as R;
  };
}

// ---------------------------------------------------------------------- Proxy
export class BigIndex {
  static built = 0;
  readonly data = new Map<number, number>();
  constructor(size = 200_000) {
    BigIndex.built += 1;
    for (let i = 0; i < size; i++) this.data.set(i, i * 2);
  }
  lookup(key: number): number {
    return this.data.get(key) as number;
  }
}

// Proxy virtual com o Proxy do próprio JavaScript: cria o objeto real no primeiro uso.
export function lazy<T extends object>(factory: () => T): T {
  let real: T | undefined;
  const get = (): T => (real ??= factory());
  return new Proxy({} as T, {
    get: (_t, prop) => {
      const target = get();
      const value = Reflect.get(target, prop, target);
      return typeof value === "function" ? value.bind(target) : value;
    },
    getPrototypeOf: () => Reflect.getPrototypeOf(get()), // faz o instanceof enxergar a classe real
  });
}

// Proxy de proteção: checa o papel antes de repassar.
export function protect(inner: UserRepo, role: string): UserRepo {
  return new Proxy(inner, {
    get: (target, prop, receiver) => {
      if (prop === "get" && role !== "admin" && role !== "support") {
        throw new Error(`o papel '${role}' não pode consultar usuários`);
      }
      return Reflect.get(target, prop, receiver);
    },
  });
}
