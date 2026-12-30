// O desenho "de livro", num arquivo só para caber aqui (no Python, são 6 arquivos).
export interface DiscountStrategy { apply(totalCents: number): number }
export interface CouponRecord { kind: string; value: number; cap?: number }
export interface CouponRepository { findByCode(code: string): CouponRecord | undefined }

class PercentDiscountStrategy implements DiscountStrategy {
  #percent: number;
  constructor(percent: number) { this.#percent = percent; }
  apply(t: number): number { return t - Math.floor((t * this.#percent) / 100); }
}
class FixedDiscountStrategy implements DiscountStrategy {
  #amount: number;
  constructor(amount: number) { this.#amount = amount; }
  apply(t: number): number { return Math.max(0, t - this.#amount); }
}
class CappedPercentDiscountStrategy implements DiscountStrategy {
  #percent: number;
  #cap: number;
  constructor(percent: number, cap: number) { this.#percent = percent; this.#cap = cap; }
  apply(t: number): number { return t - Math.min(Math.floor((t * this.#percent) / 100), this.#cap); }
}
class NoDiscountStrategy implements DiscountStrategy { apply(t: number): number { return t; } }

export class DiscountStrategyFactory {
  create(c: CouponRecord | undefined): DiscountStrategy {
    if (!c) return new NoDiscountStrategy();
    if (c.kind === "percent") return new PercentDiscountStrategy(c.value);
    if (c.kind === "percent_capped") return new CappedPercentDiscountStrategy(c.value, c.cap ?? 0);
    if (c.kind === "fixed") return new FixedDiscountStrategy(c.value);
    throw new Error(`unknown coupon kind: ${c.kind}`);
  }
}

export class InMemoryCouponRepository implements CouponRepository {
  #data = new Map<string, CouponRecord>([
    ["BEMVINDO10", { kind: "percent", value: 10 }],
    ["MENOS5", { kind: "fixed", value: 500 }],
    ["BLACK20", { kind: "percent_capped", value: 20, cap: 5000 }],
  ]);
  findByCode(code: string): CouponRecord | undefined { return this.#data.get(code); }
}

export interface ApplyCouponRequest { totalCents: number; code: string }
export interface ApplyCouponResponse { totalCents: number }
export class EventBus {
  #subs: Array<(e: [string, string, number]) => void> = [];
  publish(e: [string, string, number]): void { for (const s of this.#subs) s(e); }
}

export class DiscountService {
  #repo: CouponRepository;
  #factory: DiscountStrategyFactory;
  #bus: EventBus;
  constructor(repo: CouponRepository, factory: DiscountStrategyFactory, bus: EventBus) {
    this.#repo = repo; this.#factory = factory; this.#bus = bus;
  }
  execute(req: ApplyCouponRequest): ApplyCouponResponse {
    const result = this.#factory.create(this.#repo.findByCode(req.code)).apply(req.totalCents);
    this.#bus.publish(["CouponApplied", req.code, result]);
    return { totalCents: result };
  }
}

const service = new DiscountService(new InMemoryCouponRepository(), new DiscountStrategyFactory(), new EventBus());
export const applyCoupon = (totalCents: number, code: string): number => service.execute({ totalCents, code }).totalCents;
